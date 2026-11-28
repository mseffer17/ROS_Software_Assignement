"""Faux ESP32 : simule le firmware côté élec pour tester le software SANS matériel.

Crée un port série virtuel (pseudo-terminal) et affiche son chemin, par ex. /dev/pts/3.
Il parle exactement le protocole du banc :
  - reçoit V <roue> <rpm>, STOP, HB ;
  - simule un moteur du 1er ordre (constante de temps 0,3 s) + un peu de bruit ;
  - renvoie S 0 <rpm> <état> à 20 Hz ;
  - watchdog : sans message pendant 500 ms -> moteur coupé, état WDOG.

Terminal 1 : ros2 run wheel_bench fake_esp32           (ou : python3 fake_esp32.py, pas besoin de ROS)
Terminal 2 : ros2 run wheel_bench motor_node --ros-args -p port:=/tmp/fake_esp32
Terminal 3 : ros2 run wheel_bench teleop_key
Terminal 4 : ros2 topic echo /wheel_state

Utile aussi pour la démo CDR des tests 4 (commandes Pi) et 5 (watchdog : Ctrl+C sur motor_node).
"""
import os
import random
import select
import sys
import time
import tty

try:
    from wheel_bench import protocol
except ImportError:                      # lancé directement : python3 fake_esp32.py
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from wheel_bench import protocol

LINK = '/tmp/fake_esp32'
TAU = 0.3          # s, temps de réponse du moteur simulé
TELEMETRY_DT = 0.05  # 20 Hz


def main():
    master, slave = os.openpty()
    tty.setraw(slave)                    # pas d'écho, octets bruts comme un vrai port série
    slave_name = os.ttyname(slave)
    try:
        if os.path.islink(LINK) or os.path.exists(LINK):
            os.remove(LINK)
        os.symlink(slave_name, LINK)
        shown = f'{LINK}  (-> {slave_name})'
    except OSError:
        shown = slave_name
    print(f'Faux ESP32 prêt sur {shown}')
    print('Ctrl+C pour arrêter.\n')

    target, rpm, state = 0.0, 0.0, 'WDOG'
    last_msg = 0.0
    last_tick = time.monotonic()
    last_tx = 0.0
    buffer = b''

    try:
        while True:
            ready = select.select([master], [], [], 0.01)[0]
            now = time.monotonic()
            if ready:
                try:
                    buffer += os.read(master, 1024)
                except OSError:
                    buffer = b''
                *lines, buffer = buffer.split(b'\n')
                for raw in lines:
                    cmd = protocol.parse_command(raw.decode(errors='replace'))
                    if cmd is None:
                        continue
                    last_msg = now
                    if cmd[0] == 'V' and cmd[1] == 0:
                        target = protocol.clamp(cmd[2], 170.0)
                    elif cmd[0] == 'STOP':
                        target = 0.0
                    if state == 'WDOG':
                        print('[ESP32] liaison OK')
                    state = 'OK'

            # Watchdog 500 ms
            if state == 'OK' and now - last_msg > protocol.WATCHDOG_S:
                target, state = 0.0, 'WDOG'
                print('[ESP32] WATCHDOG : plus de message depuis 500 ms -> moteur coupé')

            # Moteur simulé (1er ordre)
            dt = now - last_tick
            last_tick = now
            rpm += (target - rpm) * min(1.0, dt / TAU)
            if state == 'WDOG':
                rpm = 0.0

            if now - last_tx >= TELEMETRY_DT:
                last_tx = now
                noise = random.uniform(-1.0, 1.0) if abs(rpm) > 1 else 0.0
                try:
                    os.write(master, protocol.fmt_state(0, rpm + noise, state).encode())
                except OSError:
                    pass
    except KeyboardInterrupt:
        print('\nFaux ESP32 arrêté.')
    finally:
        if os.path.islink(LINK):
            os.remove(LINK)


if __name__ == '__main__':
    main()
