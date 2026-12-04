// SPDX-License-Identifier: GPL-3.0-or-later
// Xenoblade Chronicles 2 - Nintendo Switch 2 Edition: la ficha del juego para el runtime
// (copia de runtime/games/xc2ns2, con los nombres del port Linux).
#pragma once
#include <cstdint>
#include "nxrt/game.h"

void nxrt_register_game_xc2ns2_core();

namespace nxrt::games::xc2ns2 {
const game::Info& data_info();
const game::Info& core_info();
}  // namespace nxrt::games::xc2ns2
