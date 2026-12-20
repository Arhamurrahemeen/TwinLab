/* Host harness: exposes vibfeat_compute to ctypes so the firmware code can be tested against features.extract_xyz. */
#define _USE_MATH_DEFINES
#include "../../firmware/twinlab_rig_v1/main/vibfeat.h"

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

EXPORT void vf_extract(const int16_t *s, int n, float lsb, float fs, float rpm, float *out8) {
    vibfeat_t o;
    vibfeat_compute((const int16_t (*)[3])s, n, lsb, fs, rpm, &o);
    out8[0] = o.rms; out8[1] = o.peak; out8[2] = o.crest; out8[3] = o.kurtosis;
    out8[4] = o.a1x; out8[5] = o.a2x; out8[6] = o.a3x; out8[7] = o.resid_frac;
}
