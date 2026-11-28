"""Protocole Pi <-> ESP32 (une ligne de texte par message, USB série 115200 bauds).

Pi -> ESP32 :  V <roue> <rpm>   consigne de vitesse signée (10 Hz)
               STOP             arrêt moteur, frein actif (événement)
               HB               heartbeat, évite le watchdog 500 ms (10 Hz)
ESP32 -> Pi :  S <roue> <rpm> <état>   télémétrie, vitesse mesurée (20 Hz)

Ce fichier ne dépend pas de ROS : il est utilisé par motor_node ET par fake_esp32,
et peut être testé seul (voir test/test_protocol.py).
"""

BAUD = 115200
WATCHDOG_S = 0.5


def clamp(value, limit):
    """Sature value dans [-limit, +limit]."""
    return max(-limit, min(limit, value))


def fmt_speed(wheel, rpm):
    return f'V {int(wheel)} {int(round(rpm))}\n'


def fmt_stop():
    return 'STOP\n'


def fmt_heartbeat():
    return 'HB\n'


def fmt_state(wheel, rpm, state):
    return f'S {int(wheel)} {rpm:.1f} {state}\n'


def parse_state(line):
    """'S 0 52.3 OK' -> (0, 52.3, 'OK'). Renvoie None si la ligne est invalide."""
    parts = line.strip().split()
    if len(parts) != 4 or parts[0] != 'S':
        return None
    try:
        return int(parts[1]), float(parts[2]), parts[3]
    except ValueError:
        return None


def parse_command(line):
    """Côté ESP32 : 'V 0 80' -> ('V', 0, 80.0) ; 'STOP' -> ('STOP',) ; 'HB' -> ('HB',)."""
    parts = line.strip().split()
    if not parts:
        return None
    if parts[0] in ('STOP', 'HB') and len(parts) == 1:
        return (parts[0],)
    if parts[0] == 'V' and len(parts) == 3:
        try:
            return ('V', int(parts[1]), float(parts[2]))
        except ValueError:
            return None
    return None
