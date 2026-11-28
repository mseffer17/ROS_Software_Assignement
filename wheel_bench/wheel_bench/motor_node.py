"""MotorNode : relaie les commandes ROS vers l'ESP32 et la télémétrie ESP32 vers ROS.

  /wheel_cmd    (std_msgs/Float32, rpm)  --> saturé à ±max_rpm --> 'V <roue> <rpm>' + 'HB' toutes les 100 ms
                                                                   'STOP' quand la consigne passe à 0
  /wheel_state  (std_msgs/Float32, rpm)  <-- 'S <roue> <rpm> <état>' lu en continu (20 Hz)
  /wheel_status (std_msgs/String)        <-- <état> (OK, STALL, WDOG, ...) + 'DISCONNECTED' si l'USB tombe

Sécurités côté Pi (en plus du watchdog ESP32 et de l'arrêt d'urgence matériel) :
  - si plus aucun /wheel_cmd depuis cmd_timeout s (téléop plantée), la consigne repasse à 0 ;
  - si le port série tombe, on le signale et on retente toutes les secondes ;
  - à l'arrêt du nœud (Ctrl+C), on envoie STOP avant de fermer le port.

Paramètres : port, baud, wheel, max_rpm, cmd_timeout
  ros2 run wheel_bench motor_node --ros-args -p port:=/dev/ttyUSB0
"""
import serial
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32, String

from wheel_bench import protocol


class MotorNode(Node):

    def __init__(self):
        super().__init__('motor_node')
        self.port = self.declare_parameter('port', '/dev/ttyUSB0').value
        self.baud = self.declare_parameter('baud', protocol.BAUD).value
        self.wheel = self.declare_parameter('wheel', 0).value
        self.max_rpm = float(self.declare_parameter('max_rpm', 170.0).value)
        self.cmd_timeout = float(self.declare_parameter('cmd_timeout', 1.0).value)

        self.target = 0.0
        self.last_cmd_time = None
        self.stop_sent = False
        self.last_state = None
        self.ser = None
        self.rx_buffer = b''

        self.create_subscription(Float32, 'wheel_cmd', self.cmd_callback, 10)
        self.speed_pub = self.create_publisher(Float32, 'wheel_state', 10)
        self.status_pub = self.create_publisher(String, 'wheel_status', 10)

        self.create_timer(0.1, self.send_loop)     # 10 Hz : consigne + heartbeat
        self.create_timer(0.01, self.read_loop)    # lecture série (l'ESP32 envoie à 20 Hz)
        self.create_timer(1.0, self.ensure_connected)

        self.get_logger().info(
            f'MotorNode started (port={self.port}, baud={self.baud}, wheel={self.wheel}, '
            f'max_rpm={self.max_rpm})')
        self.ensure_connected()

    # ---------- ROS -> ESP32 ----------
    def cmd_callback(self, msg):
        rpm = protocol.clamp(msg.data, self.max_rpm)
        if rpm != msg.data:
            self.get_logger().warn(f'Consigne {msg.data:.0f} rpm saturée à {rpm:.0f} rpm')
        self.target = rpm
        self.last_cmd_time = self.get_clock().now()

    def send_loop(self):
        # Sécurité : plus de commande récente -> consigne nulle
        if self.last_cmd_time is not None and self.target != 0.0:
            age = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9
            if age > self.cmd_timeout:
                self.get_logger().warn(f'Aucune /wheel_cmd depuis {age:.1f} s -> STOP')
                self.target = 0.0

        if self.ser is None:
            return
        if self.target == 0.0:
            if not self.stop_sent:
                self.write(protocol.fmt_stop())
                self.stop_sent = True
        else:
            self.write(protocol.fmt_speed(self.wheel, self.target))
            self.stop_sent = False
        self.write(protocol.fmt_heartbeat())

    def write(self, line):
        try:
            self.ser.write(line.encode('ascii'))
        except (serial.SerialException, OSError) as err:
            self.on_disconnect(err)

    # ---------- ESP32 -> ROS ----------
    def read_loop(self):
        if self.ser is None:
            return
        try:
            waiting = self.ser.in_waiting
            if not waiting:
                return
            self.rx_buffer += self.ser.read(waiting)
        except (serial.SerialException, OSError) as err:
            self.on_disconnect(err)
            return

        *lines, self.rx_buffer = self.rx_buffer.split(b'\n')
        for raw in lines:
            line = raw.decode('ascii', errors='replace').strip()
            if line:
                self.handle_line(line)

    def handle_line(self, line):
        parsed = protocol.parse_state(line)
        if parsed is None:
            self.get_logger().warn(f'Ligne série non reconnue : "{line}"')
            return
        wheel, rpm, state = parsed
        if wheel != self.wheel:
            return
        self.speed_pub.publish(Float32(data=rpm))
        self.publish_status(state)

    def publish_status(self, state):
        if state != self.last_state:
            if state == 'OK':
                self.get_logger().info(f'État ESP32 : {state}')
            else:
                self.get_logger().error(f'État ESP32 : {state}')
            self.last_state = state
        self.status_pub.publish(String(data=state))

    # ---------- Connexion série ----------
    def ensure_connected(self):
        if self.ser is not None:
            return
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0)
            self.rx_buffer = b''
            self.stop_sent = False
            self.get_logger().info(f'Port série {self.port} ouvert')
        except (serial.SerialException, OSError) as err:
            self.ser = None
            if self.last_state != 'DISCONNECTED':
                self.get_logger().error(f'Impossible d\'ouvrir {self.port} : {err} (nouvel essai chaque seconde)')
            self.publish_status('DISCONNECTED')

    def on_disconnect(self, err):
        self.get_logger().error(f'Liaison série perdue : {err}')
        try:
            self.ser.close()
        except Exception:
            pass
        self.ser = None
        self.publish_status('DISCONNECTED')

    def shutdown(self):
        if self.ser is not None:
            self.write(protocol.fmt_stop())
            try:
                self.ser.close()
            except Exception:
                pass


def main(args=None):
    rclpy.init(args=args)
    node = MotorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
