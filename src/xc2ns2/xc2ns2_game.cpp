// SPDX-License-Identifier: GPL-3.0-or-later
// Ficha de Xenoblade Chronicles 2 (Switch 2 Edition, retail 3.0.1). main.npdm: "Application", pila 0x100000,
// prioridad 44, núcleo 0. Los tamaños de partida son los que usa el port probado.
#include "xc2ns2_game.h"
#include "nxrt/services.h"

namespace nxrt::games::xc2ns2 {

const game::Info& data_info() {
    static const game::Info info = [] {
        game::Info g;
        g.id = "xc2ns2";
        g.title = "Xenoblade Chronicles 2 (Switch 2 Edition)";
        g.product = "Xenoblade Chronicles 2 NS2 PC";
        g.short_title = "Xenoblade 2";
        g.program_id = 0x0100E95004038000ull;
        g.version = "3.0.1";
        g.main_base = 0x7100000000ull;
        // control.nacp is not in the dump: the NS2 build keeps every language of the original
        // (JPja USen EUen EUfr EUde EUit EUes KRko CNzh TWzh).
        g.languages = (1u << 0) | (1u << 1) | (1u << 2) | (1u << 3) | (1u << 4) | (1u << 5) | (1u << 7) | (1u << 12) | (1u << 13) |
                      (1u << 14) | (1u << 15) | (1u << 16);
        g.platform = game::Platform::Switch2;
        g.nvn_api_minor = 30;
        g.present_interval_hz = 0;             // XC2 paces itself ([nvn] present_interval_hz supplies the rate)
        g.frame_gen_hudless_default = true;    // XC2 draws its HUD directly (blended) onto the window texture after DLSS eval
        g.exe_name = "xc2_boot";
        g.setup_exe_name = "xc2_setup";
        g.launcher_ini = "xc2ns2_launcher.ini";
        g.game_ini = "xc2ns2.ini";
        g.shader_pack = "shader_cache.xc2ns2shc";
        g.save_folder = "Xenoblade2NS2RecompPC";
        g.jc2_mouse_default = "";              // auto: XC2 has no pointer UI
        return g;
    }();
    return info;
}

namespace {

// Read from the dump's main.npdm: process "Application", main thread stack 0x100000 (1 MiB, at 0x1C),
// main thread priority 0x2C = 44 on core 0.
void title_defaults(services::TitleProfile& p) {
    p.program_id = data_info().program_id;
    p.name = data_info().title;
    p.display_version = data_info().version;
    p.supported_languages = data_info().languages;
    p.account_save_size = 0x4000000;
    p.account_save_journal = 0x4000000;
    p.device_save_size = 0x4000000;
    p.device_save_journal = 0x4000000;
    p.main_thread_stack = 0x100000;
    p.main_thread_priority = 44;
    p.main_thread_core = 0;
    p.system_resource_size = 0x6000000;        // el mismo valor con el que arranca el port probado
    p.firmware = "20.0.0";
    p.user_nickname = "Player";
    p.user_uid_hi = 0x0000000000000001ull;
    p.user_uid_lo = 0x5843324e53325263ull;     // "XC2NS2Rc"
}

}  // namespace

const game::Info& core_info() {
    static const game::Info info = [] {
        game::Info g = data_info();
        g.title_defaults = &title_defaults;
        // The DLC's openings are AV1 .webm and the game's movie player takes movie::VideoDecoder from its movie
        // module; the host one (media/movie_vdec.cpp, dav1d) hands it CPU frames.
        g.movie_video_decoder = true;
        return g;
    }();
    return info;
}

}  // namespace nxrt::games::xc2ns2

void nxrt_register_game_xc2ns2_core() { nxrt::game::set_current(&nxrt::games::xc2ns2::core_info()); }
