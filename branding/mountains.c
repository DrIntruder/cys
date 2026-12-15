/* Draws the mountains of the Cys wallpaper: RGBA floats on stdout.
   usage: mountains WIDTH HEIGHT   (coordinates are in units of a 1672 x 941 picture) */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define GX 4096
#define GZ 2600
static float H[GZ][GX], F[GZ][GX];
static const float X0 = -7.5f, X1 = 7.5f, Z0 = 6.0f, Z1 = 16.0f;

static float hash(int x, int y) {
	unsigned n = (unsigned)x * 374761393u + (unsigned)y * 668265263u;
	n = (n ^ (n >> 13)) * 1274126177u;
	return ((n ^ (n >> 16)) & 0xffffff) / 16777215.0f;
}
static float noise(float x, float y) {
	int i = (int)floorf(x), j = (int)floorf(y);
	float u = x - i, v = y - j;
	u = u * u * u * (u * (u * 6 - 15) + 10), v = v * v * v * (v * (v * 6 - 15) + 10);
	float a = hash(i, j), b = hash(i + 1, j), c = hash(i, j + 1), d = hash(i + 1, j + 1);
	return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
static float ridged(float x, float y) {
	float sum = 0, amp = 0.55f, weight = 1;
	for (int o = 0; o < 10; o++) {
		float n = 1 - fabsf(2 * noise(x, y) - 1);
		n *= n * weight;
		weight = fminf(1, fmaxf(0, n * 2));
		sum += n * amp, amp *= 0.52f;
		float t = x * 1.62f - y * 1.18f;
		y = x * 1.18f + y * 1.62f + 7.3f, x = t + 3.1f;
	}
	return sum;
}
static float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static float smooth(float a, float b, float v) { v = clampf((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); }

int main(int argc, char **argv) {
	int W = atoi(argv[1]), HT = atoi(argv[2]);
	float s = W / 1672.0f;
	/* apex x, apex y, distance, width */
	const float peak[][4] = {
		{888, 270, 10, 1.75f}, {575, 340, 9.2f, 1.45f}, {225, 355, 11, 1.75f}, {1205, 402, 12, 1.8f},
		{1480, 372, 11.5f, 1.8f}, {20, 425, 12, 1.7f}, {1075, 400, 10.4f, 1.6f},
		{420, 420, 12.5f, 1.6f}, {1660, 440, 10.5f, 1.6f}};
#pragma omp parallel for
	for (int j = 0; j < GZ; j++)
		for (int i = 0; i < GX; i++) {
			float x = X0 + (X1 - X0) * i / GX, z = Z0 + (Z1 - Z0) * j / GZ, best = 0;
			float wx = x + 0.22f * (noise(x * 1.7f + 9, z * 1.7f) - .5f), wz = z + 0.22f * (noise(x * 1.7f, z * 1.7f + 5) - .5f);
			for (unsigned k = 0; k < sizeof peak / sizeof *peak; k++) {
				float px = (peak[k][0] - 836) / 1672 * peak[k][2], ph = (683 - peak[k][1]) / 1672 * peak[k][2];
				float d = hypotf(wx - px, (wz - peak[k][2]) * 1.1f) / (ph * peak[k][3]);
				if (d < 1) best = fmaxf(best, ph * powf(1 - d, 1.12f) + 0.0f);
			}
			float r = 0.62f * ridged(x * 0.95f + 4.2f, z * 0.95f + 1.7f) + 0.50f * ridged(x * 2.3f + 1.2f, z * 2.3f + 8.7f);
			F[j][i] = r;
			H[j][i] = best * (0.87f + 0.23f * r) + 0.07f * r + 0.05f * noise(x * 3, z * 3);
		}
	float *out = calloc((size_t)W * HT * 4, sizeof *out);
#pragma omp parallel for schedule(dynamic, 16)
	for (int col = 0; col < W; col++) {
		float dirx = (col / s - 836) / 1672, ybuf = HT;
		for (float z = 6.6f; z < 15.6f; z += 0.0022f) {
			float x = dirx * z, gx = (x - X0) / (X1 - X0) * GX, gz = (z - Z0) / (Z1 - Z0) * GZ;
			int i = (int)gx, j = (int)gz;
			if (i < 2 || i > GX - 4 || j < 2 || j > GZ - 4) continue;
			float u = gx - i, v = gz - j;
#define S(A) ((A[j][i] * (1 - u) + A[j][i + 1] * u) * (1 - v) + (A[j + 1][i] * (1 - u) + A[j + 1][i + 1] * u) * v)
			float h = S(H), y = (683 - h / z * 1672) * s;
			if (y >= ybuf) continue;
			float dx = (H[j][i + 2] - H[j][i - 2]) / (4 * (X1 - X0) / GX), dz = (H[j + 2][i] - H[j - 2][i]) / (4 * (Z1 - Z0) / GZ);
			float len = sqrtf(dx * dx + dz * dz + 1), nx = -dx / len, ny = 1 / len, nz = -dz / len;
			float blue = fmaxf(0, nx * -0.80f + ny * 0.42f + nz * -0.30f), violet = fmaxf(0, nx * 0.84f + ny * 0.42f + nz * -0.24f);
			float cx = col / s, right = smooth(560, 1060, cx);
			float ridge = S(F), snow = smooth(0.46f, 0.86f, ridge + 0.22f * ny) * smooth(0.75f, 1.9f, h + 0.5f * ridge);
			float albedo = 0.13f + 0.80f * snow, crease = smooth(0.10f, 0.85f, ridge);
			float near = expf(-powf((cx - 838) / 520, 2));
			blue *= (0.28f + 0.75f * (1 - right)) * (0.45f + 0.75f * near), violet *= (0.06f + 1.05f * right) * (0.40f + 0.90f * near);
			float L[3] = {0.030f + 0.16f * blue + 0.70f * violet, 0.045f + 0.36f * blue + 0.20f * violet, 0.150f + 1.10f * blue + 1.15f * violet};
			float yy = y / s, mist = 0.80f * smooth(520, 690, yy) + 0.10f * smooth(9, 14, z);
			float M[3] = {0.135f + 0.10f * right, 0.165f - 0.03f * right, 0.62f};
			for (int row = (int)fmaxf(0, floorf(y)); row < (int)ceilf(ybuf) && row < HT; row++) {
				float cover = row < y ? 1 - (y - row) : 1, *p = out + 4 * ((size_t)row * W + col);
				if (p[3] > 0.999f) continue;
				float a = cover * (1 - p[3]);
				for (int c = 0; c < 3; c++) p[c] += a * (L[c] * albedo * (0.45f + 0.70f * crease) * (1 - 0.55f * smooth(395, 520, yy)) * (1 - mist) + M[c] * mist * 0.62f);
				p[3] += a;
			}
			ybuf = y;
		}
	}
	fwrite(out, sizeof *out, (size_t)W * HT * 4, stdout);
	return 0;
}
