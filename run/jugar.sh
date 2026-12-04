#!/usr/bin/env bash
# Lanza Xenoblade Chronicles 2 (Switch 2 Edition) nativo en Linux.
#   - 4K (3840x2160) con NVIDIA NGX DLSS 4 (Preset M)
#   - Audio nativo Linux por SDL3 (PipeWire / PulseAudio / ALSA), Opus de software
#   - Mando (Xbox / PlayStation / Pro Controller vía SDL3) + teclado
#   - Menú de opciones en juego: ESC (o F1)
#   - Pantalla completa: F11 / Alt+Enter
set -u
cd "$(dirname "$0")" || exit 1

export MANGOHUD=0
export DISABLE_MANGOHUD=1
export XC2_301_BOOTPARAM=1                        # bloque de arranque del SDK 3.0.1 (hilo principal)
export XC2_301_VAMM=1                             # inicializa el gestor de memoria virtual del SDK
export XC2_301_OPUS=1                             # decodificador Opus de software
export XC2_301_AUDIO=1
export NXRT_NVN_FRONT_FACE_MODE=2               # orientacion correcta de caras en XC2 3.0.1 (evita suelo invisible / modelos negros)
export NXRT_NVN_QUAD_SPLIT=16                    # subdivision de quads del mar de nubes en XC2
export NXRT_IPC_STUB_RESULT=0                            # nn::audio -> sink del runtime
export NXRT_SYSTEM_LANGUAGE=${NXRT_SYSTEM_LANGUAGE:-LatinAmericanSpanish}
export NXRT_FS_SAVE_DIR="$PWD/save"
export NXRT_INI="$PWD/nxrt.ini"
export NXRT_AUDIO_SINK=${NXRT_AUDIO_SINK:-auto}

exec ../build/boot/xc2_boot --exefs "$(cd .. && pwd)/dump/exefs" --gfx window "$@"
