"""Téléop clavier : flèche haut/bas = ±10 rpm, espace = STOP, q = quitter.

Publie /wheel_cmd (std_msgs/Float32) à 10 Hz en continu : si ce nœud plante,
MotorNode ne reçoit plus rien et remet la consigne à 0 (cmd_timeout).
Touches de secours si les flèches ne passent pas : w / s.

  ros2 run wheel_bench teleop_key
"""
import os
import select
import sys
import termios
import tty

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32

STEP = 10.0
MAX_RPM = 170.0

HELP = """
  Téléop roue -- flèche haut/bas (ou w/s) : ±10 rpm | espace : STOP | q : quitter
"""


class TeleopKey(Node):

    def __init__(self):
        super().__init__('teleop_key')
        self.step = float(self.declare_parameter('step', STEP).value)
        self.max_rpm = float(self.declare_parameter('max_rpm', MAX_RPM).value)
        self.target = 0.0
        self.pub = self.create_publisher(Float32, 'wheel_cmd', 10)
        self.create_timer(0.1, self.publish)        # 10 Hz
        self.create_timer(0.02, self.read_keys)
        self.quit = False
        print(HELP)
        self.show()

    def read_keys(self):
        fd = sys.stdin.fileno()
        if not select.select([fd], [], [], 0)[0]:
            return
        keys = os.read(fd, 32).decode(errors='ignore')
        i = 0
        while i < len(keys):
            if keys.startswith('\x1b[A', i):
                self.change(+self.step)
                i += 3
                continue
            if keys.startswith('\x1b[B', i):
                self.change(-self.step)
                i += 3
                continue
            k = keys[i].lower()
            if k == 'w':
                self.change(+self.step)
            elif k == 's':
                self.change(-self.step)
            elif k == ' ':
                self.target = 0.0
                self.show()
            elif k == 'q':
                self.target = 0.0
                self.publish()
                self.quit = True
            i += 1

    def change(self, delta):
        self.target = max(-self.max_rpm, min(self.max_rpm, self.target + delta))
        self.show()

    def show(self):
        sys.stdout.write(f'\r  consigne : {self.target:+5.0f} rpm   ')
        sys.stdout.flush()

    def publish(self):
        self.pub.publish(Float32(data=self.target))


def main(args=None):
    if not sys.stdin.isatty():
        print('teleop_key doit être lancé dans un vrai terminal (ros2 run, pas ros2 launch).')
        return
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    rclpy.init(args=args)
    node = TeleopKey()
    try:
        tty.setcbreak(fd)          # touches lues une par une, Ctrl+C reste actif
        while rclpy.ok() and not node.quit:
            rclpy.spin_once(node, timeout_sec=0.05)
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        node.target = 0.0
        node.publish()             # dernière consigne : 0
        print()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
