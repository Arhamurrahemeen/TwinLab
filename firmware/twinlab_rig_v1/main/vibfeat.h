/* vibfeat.h — vibration window features for the rig (header-only, no ESP-IDF dependencies).
 *
 * Mirrors backend/engine/features.py extract_xyz() so the laptop engine and the rig agree.
 * tests/engine/test_firmware_vibfeat.py compiles this on the host and checks it against the Python reference.
 *
 * Input: n raw MPU6050 samples (3 axes, int16), lsb_per_g, sample rate fs, running speed rpm (<= 0 = unknown).
 * Output: rms, peak, crest, kurtosis, a1x, a2x, a3x, resid_frac. Unknown values are NAN.
 */
#ifndef VIBFEAT_H
#define VIBFEAT_H

#include <math.h>
#include <stdint.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define VF_MAXN 512
#define VF_BIN_TOL 2
#define VF_NYQ_MARGIN 0.95f
#define VF_HANN_ENBW 1.5f

typedef struct { float rms, peak, crest, kurtosis, a1x, a2x, a3x, resid_frac; } vibfeat_t;

static float vf_xw[3][VF_MAXN];          /* windowed, gravity-removed samples (g) */
static float vf_w[VF_MAXN];              /* Hann window, same definition as numpy.hanning */
static float vf_pw[VF_MAXN / 2 + 1];     /* power per FFT bin, summed over axes */
static uint8_t vf_have[VF_MAXN / 2 + 1];

/* |X_k|^2 of one windowed axis by Goertzel (same as an FFT bin k). */
static float vf_goertzel(const float *x, int n, int k) {
    float coeff = 2.0f * cosf(2.0f * (float)M_PI * (float)k / (float)n);
    float s1 = 0, s2 = 0;
    for (int i = 0; i < n; i++) { float s0 = x[i] + coeff * s1 - s2; s2 = s1; s1 = s0; }
    return s1 * s1 + s2 * s2 - coeff * s1 * s2;
}

static void vibfeat_compute(const int16_t (*s)[3], int n, float lsb_per_g, float fs, float rpm, vibfeat_t *o) {
    o->rms = o->peak = o->crest = o->kurtosis = 0.0f;
    o->a1x = o->a2x = o->a3x = o->resid_frac = NAN;
    if (n < 8 || n > VF_MAXN) return;

    double mean[3] = {0, 0, 0};
    for (int i = 0; i < n; i++) for (int a = 0; a < 3; a++) mean[a] += s[i][a];
    for (int a = 0; a < 3; a++) mean[a] /= n;

    double p2 = 0, p4 = 0, peak2 = 0;
    for (int i = 0; i < n; i++) {
        double sq = 0;
        for (int a = 0; a < 3; a++) {
            double d = (s[i][a] - mean[a]) / lsb_per_g;
            vf_xw[a][i] = (float)d;
            sq += d * d;
            p4 += d * d * d * d;
        }
        p2 += sq;
        if (sq > peak2) peak2 = sq;
    }
    double power = p2 / n;
    double rms = sqrt(power);
    o->rms = (float)rms;
    o->peak = (float)sqrt(peak2);
    o->crest = rms > 1e-12 ? (float)(sqrt(peak2) / rms) : 0.0f;
    o->kurtosis = power > 1e-18 ? (float)((p4 / n) / (power * power)) : 0.0f;

    if (!(rpm > 0)) return;

    double wsum = 0;
    for (int i = 0; i < n; i++) { vf_w[i] = 0.5f - 0.5f * cosf(2.0f * (float)M_PI * (float)i / (float)(n - 1)); wsum += vf_w[i]; }
    double total = 0;
    for (int a = 0; a < 3; a++)
        for (int i = 0; i < n; i++) { vf_xw[a][i] *= vf_w[i]; total += (double)vf_xw[a][i] * vf_xw[a][i]; }
    total *= 0.5 * n;                                   /* Parseval: positive-frequency power */

    int nb = n / 2 + 1;
    for (int k = 0; k < nb; k++) { vf_have[k] = 0; vf_pw[k] = 0; }
    float df = fs / (float)n, f1 = rpm / 60.0f;
    float scale = (float)((2.0 / wsum) * (2.0 / wsum));
    float *amp[3] = { &o->a1x, &o->a2x, &o->a3x };
    for (int order = 1; order <= 3; order++) {
        float f = order * f1;
        if (f > VF_NYQ_MARGIN * fs / 2.0f) continue;
        int c = (int)lrintf(f / df);                    /* ties to even, like Python's round() */
        int lo = c - VF_BIN_TOL < 1 ? 1 : c - VF_BIN_TOL;
        int hi = c + VF_BIN_TOL + 1 > nb ? nb : c + VF_BIN_TOL + 1;
        double band = 0;
        for (int k = lo; k < hi; k++) {
            if (!vf_have[k]) {
                float p = 0;
                for (int a = 0; a < 3; a++) p += vf_goertzel(vf_xw[a], n, k);
                vf_pw[k] = p;
                vf_have[k] = 1;
            }
            band += vf_pw[k];
        }
        *amp[order - 1] = sqrtf((float)band * scale / VF_HANN_ENBW);
    }
    double used = 0;
    for (int k = 1; k < nb; k++) if (vf_have[k]) used += vf_pw[k];
    double r = total <= 1e-18 ? 0.0 : 1.0 - used / total;
    o->resid_frac = (float)(r < 0 ? 0 : (r > 1 ? 1 : r));
}

/* Dominant vibration line between f_lo and 0.95*Nyquist, from the samples left in vf_xw by vibfeat_compute().
 * Independent of the tach: for a shaft-driven vibration this is the running speed (rpm = 60 * f). Returns Hz, 0 if flat.
 * *share = that bin's fraction of the total power in the scanned band (a clean single line is near 1). */
static float vibfeat_fdom(int n, float fs, float f_lo, float *share) {
    float df = fs / (float)n;
    int k0 = (int)ceilf(f_lo / df), k1 = (int)(VF_NYQ_MARGIN * fs / 2.0f / df);
    if (k0 < 1) k0 = 1;
    if (k1 > n / 2) k1 = n / 2;
    double sum = 0, best = 0; int kb = 0;
    for (int k = k0; k <= k1; k++) {
        float p = 0;
        for (int a = 0; a < 3; a++) p += vf_goertzel(vf_xw[a], n, k);
        sum += p;
        if (p > best) { best = p; kb = k; }
    }
    if (share) *share = sum > 1e-18 ? (float)(best / sum) : 0.0f;
    return kb ? kb * df : 0.0f;
}

#endif
