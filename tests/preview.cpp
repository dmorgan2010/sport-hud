// Desktop preview of the same BGRA source and factory resampling used in the car.
#include "render.hpp"
#include "cluster/video/native/native_screen.hpp"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char** argv) {
    if (argc < 6 || argc > 14) return 2;
    sport::Frame f = sport::emptyFrame(sport::diesel());
    f.rpm = atoi(argv[1]);
    f.gear = atoi(argv[2]);
    f.settings.scale.maximum = atoi(argv[3]);
    f.settings.scale.red = atoi(argv[4]);
    int* optional[] = {
        &f.settings.layout,    &f.engine, &f.oil, &f.torque, &f.lateral, &f.longitudinal, &f.settings.color,
        &f.settings.brightness};
    for (int i = 6; i < argc; ++i) *optional[i - 6] = atoi(argv[i]);
    if (!sport::valid(f.settings)) return 2;
    static uint8_t pixels[sport::Width * sport::Height * 4];
    sport::draw(pixels, f);
    FILE* out = fopen(argv[5], "wb");
    if (!out) return 1;
    fprintf(out, "P6\n277 160\n255\n");
    for (unsigned y = 0; y < 160; ++y) {
        uint8_t row[277 * 4] = {};
        kombi::pip::screen::ScreenOutput::hud_row(pixels, row, y);
        for (unsigned x = 0; x < 277; ++x) {
            const uint8_t* p = &row[4 * x];
            const uint8_t rgb[] = {p[2], p[1], p[0]};
            if (fwrite(rgb, 1, 3, out) != 3) return 1;
        }
    }
    return fclose(out) != 0;
}
