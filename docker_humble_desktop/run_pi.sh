#!/bin/bash
# Version Raspberry Pi (Ubuntu Server, sans écran) de run.sh :
# pas d'affichage X11, mais accès à /dev pour parler à l'ESP32 en USB série.
# 1) une seule fois sur la Pi :  docker build -t ghcr.io/epflxplore/base:humble-desktop -f Dockerfile.local .
# 2) à chaque fois            :  ./run_pi.sh
# Ouvrir un 2e terminal dans le même container :  docker exec -it base_humble_desktop bash
cd "$(dirname "$0")" || exit 1
parent_dir="$(cd .. && pwd)"     # le dépôt entier est monté dans ~/dev_ws/src du container

docker run -it \
    --name base_humble_desktop \
    --rm \
    --privileged \
    --net=host \
    -v /dev:/dev \
    -v "$parent_dir":/home/xplore/dev_ws/src \
    -v base_humble_desktop_home_volume:/home/xplore \
    ghcr.io/epflxplore/base:humble-desktop
