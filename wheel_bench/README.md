# wheel_bench — software du test bench roue (équipe Carotte, XRC 2026)

```
teleop_key ──/wheel_cmd (Float32, rpm)──▶ motor_node ──USB série 115200──▶ ESP32 (PID, PWM, watchdog) ──▶ DRV8871 ──▶ moteur
                                            │  ◀── S <roue> <rpm> <état> (20 Hz) ──┘
                                            ├──▶ /wheel_state  (Float32, rpm mesuré)
                                            └──▶ /wheel_status (String : OK / WDOG / STALL / DISCONNECTED)
```

| Nœud | Rôle |
|---|---|
| `motor_node` | Sature à ±170 rpm, envoie `V 0 <rpm>` + `HB` toutes les 100 ms, `STOP` quand la consigne passe à 0, publie la télémétrie. Remet la consigne à 0 si plus de `/wheel_cmd` depuis 1 s ; retente le port série chaque seconde ; envoie `STOP` à l'arrêt. |
| `teleop_key` | Flèche haut/bas (ou w/s) = ±10 rpm, espace = STOP, q = quitter. Publie à 10 Hz. |
| `fake_esp32` | Faux ESP32 sur un port série virtuel `/tmp/fake_esp32` : même protocole, moteur simulé, watchdog 500 ms. Pour tester sans matériel. |

Paramètres de `motor_node` : `port` (défaut `/dev/ttyUSB0`), `baud` (115200), `wheel` (0), `max_rpm` (170), `cmd_timeout` (1.0 s).

## 1. Tester sans matériel (Mac ou Pi)

Dans le container (`./run_mac.sh` sur Mac, `./run_pi.sh` sur la Pi) :

```bash
cd ~/dev_ws
sudo apt update && sudo apt install -y python3-serial   # seulement si l'image n'a pas été reconstruite
colcon build --packages-select wheel_bench
source install/setup.bash
```

Puis 4 terminals (`docker exec -it base_humble_desktop bash`, puis `source ~/dev_ws/install/setup.bash` dans chacun) :

```bash
ros2 run wheel_bench fake_esp32
ros2 run wheel_bench motor_node --ros-args -p port:=/tmp/fake_esp32
ros2 run wheel_bench teleop_key
ros2 topic echo /wheel_state
```

Test watchdog : Ctrl+C sur `motor_node` → le faux ESP32 affiche WATCHDOG en moins de 0,5 s.

## 2. Avec le vrai ESP32 (sur la Pi)

```bash
ls /dev/ttyUSB* /dev/ttyACM*        # trouver le port de l'ESP32 (sur la Pi, hors container)
ros2 run wheel_bench motor_node --ros-args -p port:=/dev/ttyUSB0
ros2 run wheel_bench teleop_key
```

Le firmware ESP32 (pôle élec) doit respecter le protocole : recevoir `V <roue> <rpm>`, `STOP`, `HB` et renvoyer `S <roue> <rpm> <état>` à 20 Hz.

## 3. Tests unitaires du protocole

```bash
colcon test --packages-select wheel_bench && colcon test-result --verbose
```
