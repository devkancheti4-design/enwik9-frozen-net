/* Bitwise context-mixing coder with a chosen set of evidence (contexts). Model restarts at each block.
   usage: loopcm c|e|d CTX FILE BLOCKS LO HI [OUT]
   CTX letters: 1 2 3 4 6 8 (previous bytes), s (sparse), w (word), W (word pair), x (xml tag), c (column/line above),
                l (line in page), m (match model), a (final APM on order 1). Order 0 is always on. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <ctype.h>
#define TB 22
#define TS (1u << TB)
#define MAXI 16
typedef uint32_t U32; typedef uint64_t U64;
static int sq[4096], st_[4096];
static int squash(int d) { if (d > 2047) d = 2047; if (d < -2047) d = -2047; return sq[d + 2048]; }
static int stretch(int p) { return st_[p]; }
static void tabs(void) {
  for (int i = 0; i < 4096; i++) { double x = (i - 2048) / 256.0; int v = (int)(4096.0 / (1.0 + __builtin_exp(-x))); sq[i] = v > 4095 ? 4095 : (v < 1 ? 1 : v); }
  int pi = 0;
  for (int x = -2047; x <= 2047; x++) { int v = squash(x); for (int j = pi; j <= v; j++) st_[j] = x; pi = v + 1; }
  for (int j = pi; j < 4096; j++) st_[j] = 2047;
}
static int dt[1024];
static U32 *T[MAXI]; static int NC; static char CT[MAXI];
static int useM, useA;
static U32 *MT; static U32 SM[64 * 2 + 2];
static int W[256][MAXI + 3];
static uint16_t APM[65536][33];
static U64 hashc[MAXI];
static U32 idx[MAXI]; static int sti[MAXI + 3]; static int nin;
/* byte-level state */
static unsigned char *buf; static U32 pos, blen;
static U32 c4, c8, wh, pw, tagh, lasttag, linestart, prevlinestart, line; static int intag;
static U32 mptr, mlen; static int mexp, mbyte, apmw, apmi; static int c0, bitpos;
static U64 H(U64 a, U64 b) { U64 h = (a + 0x9E3779B97F4A7C15ull) * 0xBF58476D1CE4E5B9ull ^ (b + 0x94D049BB133111EBull); h ^= h >> 31; h *= 0xD6E8FEB86659FD93ull; h ^= h >> 29; return h; }
static void reset(void) {
  for (int i = 0; i < NC; i++) for (U32 j = 0; j < TS; j++) T[i][j] = (1u << 31);
  if (useM) memset(MT, 0, sizeof(U32) * TS);
  for (int i = 0; i < 130; i++) SM[i] = 1u << 31;
  for (int i = 0; i < 256; i++) for (int j = 0; j < MAXI + 3; j++) W[i][j] = 1 << 14;
  if (useA) for (int i = 0; i < 65536; i++) for (int j = 0; j < 33; j++) APM[i][j] = squash((j - 16) * 128) * 16;
  c4 = c8 = wh = pw = tagh = lasttag = linestart = prevlinestart = line = 0; intag = 0; mptr = mlen = 0; c0 = 1; bitpos = 0;
}
static void bytectx(void) {
  for (int i = 0; i < NC; i++) {
    U64 h;
    switch (CT[i]) {
      case '1': h = c4 & 0xff; break; case '2': h = c4 & 0xffff; break; case '3': h = c4 & 0xffffff; break;
      case '4': h = c4; break; case '6': h = H(c4, c8 & 0xffff); break; case '8': h = H(c4, c8); break;
      case 's': h = (c4 >> 8) & 0xffff; break;
      case 'w': h = H(wh, 0); break; case 'W': h = H(wh, pw); break;
      case 'x': h = H(lasttag * 2 + intag, c4 & 0xff); break;
      case 'c': { U32 col = pos - linestart; U32 ab = prevlinestart + col; int above = (ab < linestart) ? buf[ab] : 0;
                  h = H(above, (c4 & 0xff) | (col < 32 ? col : 32) << 8); break; }
      case 'l': h = H(line < 63 ? line : 63, c4 & 0xffff); break;
      default: h = 0;
    }
    hashc[i] = H(h, (U64)CT[i]);
  }
  if (useM) {
    if (mlen > 0 && mptr < pos && buf[mptr] == (c4 & 0xff)) { mlen++; mptr++; } else mlen = 0;
    if (pos >= 6) {
      U32 h6 = (U32)(H(c4, c8 & 0xffff) >> (64 - TB));
      if (mlen == 0) { U32 p = MT[h6]; if (p > 0) { mptr = p; while (mlen < 32 && mlen < mptr && buf[mptr - 1 - mlen] == buf[pos - 1 - mlen]) mlen++; if (!mlen) mptr = 0; } }
      MT[h6] = pos;
    }
    mbyte = (mlen > 0 && mptr < pos) ? buf[mptr] : -1;
  }
}
static int predict(void) {
  nin = 0;
  for (int i = 0; i < NC; i++) { U64 h = hashc[i] + (U64)c0 * 0x9E3779B97F4A7C15ull; h ^= h >> 29; idx[i] = (U32)(h >> (64 - TB)); sti[nin++] = stretch(T[i][idx[i]] >> 20); }
  if (useM) {
    if (mbyte >= 0 && ((mbyte + 256) >> (8 - bitpos)) == c0) { mexp = (mbyte >> (7 - bitpos)) & 1; int L = mlen > 15 ? 15 : mlen; mexp |= L << 1; mexp += 2; }
    else mexp = 0;
    sti[nin++] = stretch(SM[mexp] >> 20);
  }
  sti[nin++] = 256;
  int *w = W[c0]; long long d = 0;
  for (int i = 0; i < nin; i++) d += (long long)w[i] * sti[i];
  int p = squash((int)(d >> 16));
  if (useA) {
    int ctx = c0 | (c4 & 0xff) << 8; int s = stretch(p) + 2048; int lo = s >> 7, wt = s & 127;
    apmi = ctx; apmw = lo * 128 + wt;
    int pa = (APM[ctx][lo] * (128 - wt) + APM[ctx][lo + 1] * wt) >> 11;
    p = (p + 3 * pa) >> 2;
  }
  p = p < 1 ? 1 : (p > 4095 ? 4095 : p);
  return p;
}
static int pmix;
static void upd(U32 *v, int y) { U32 n = *v & 1023, p = *v >> 10; long long tgt = y ? (1 << 22) - 1 : 0; p += (U32)(((tgt - (long long)p) * dt[n]) >> 16); if (n < 255) n++; *v = p << 10 | n; }
static void update(int y, int p) {
  for (int i = 0; i < NC; i++) upd(&T[i][idx[i]], y);
  if (useM) upd(&SM[mexp], y);
  int *w = W[c0]; long long d = 0; for (int i = 0; i < nin; i++) d += (long long)w[i] * sti[i];
  int pm = squash((int)(d >> 16)); int err = ((y << 12) - pm) * 6;
  for (int i = 0; i < nin; i++) w[i] += (sti[i] * err + (1 << 9)) >> 10;
  if (useA) { int lo = apmw >> 7, wt = apmw & 127; int t = y ? 65535 : 0;
    APM[apmi][lo] += ((t - APM[apmi][lo]) * (128 - wt)) >> 13; APM[apmi][lo + 1] += ((t - APM[apmi][lo + 1]) * wt) >> 13; }
  c0 = c0 * 2 + y; bitpos++;
  if (bitpos == 8) {
    int c = c0 & 255; buf[pos] = c; pos++; c8 = c8 << 8 | c4 >> 24; c4 = c4 << 8 | c;
    if (isalpha(c)) wh = (wh + tolower(c) + 1) * 773; else if (wh) { pw = wh; wh = 0; }
    if (c == '<') { intag = 1; tagh = 0; } else if (intag && (c == '>' || c == ' ')) { lasttag = tagh; intag = (c == ' ') ? 2 : 0; if (c == '>') intag = 0; }
    else if (intag == 1) tagh = tagh * 31 + c;
    if (c == '\n') { prevlinestart = linestart; linestart = pos; line++; }
    if ((c4 & 0xffffff) == (('g' << 16) | ('e' << 8) | '>') && ((c8 << 16 | c4 >> 16) & 0xffffff) == (('<' << 16) | ('p' << 8) | 'a')) line = 0;
    c0 = 1; bitpos = 0; bytectx();
  }
}
/* arithmetic coder (carryless, 32-bit) */
static U32 x1, x2, xx; static unsigned char *ob; static size_t on, ocap, ip;
static void putb(int c) { if (on == ocap) { ocap = ocap * 2 + 1024; ob = realloc(ob, ocap); } ob[on++] = c; }
static void enc(int y, int p) { U32 xm = x1 + (U32)(((U64)(x2 - x1) * (U32)p) >> 12); if (y) x2 = xm; else x1 = xm + 1;
  while (((x1 ^ x2) & 0xff000000) == 0) { putb(x2 >> 24); x1 <<= 8; x2 = (x2 << 8) | 255; } }
static unsigned char *ib; static size_t in_;
static int getb(void) { return ip < in_ ? ib[ip++] : 0; }
static int dec(int p) { U32 xm = x1 + (U32)(((U64)(x2 - x1) * (U32)p) >> 12); int y = xx <= xm; if (y) x2 = xm; else x1 = xm + 1;
  while (((x1 ^ x2) & 0xff000000) == 0) { x1 <<= 8; x2 = (x2 << 8) | 255; xx = (xx << 8) | getb(); } return y; }
int main(int argc, char **argv) {
  if (argc < 7) { fprintf(stderr, "usage\n"); return 1; }
  char mode = argv[1][0]; const char *ctx = argv[2];
  tabs(); for (int i = 0; i < 1024; i++) dt[i] = (int)(65536.0 / (i + 1.6));
  NC = 0; useM = useA = 0; CT[NC++] = '0';
  for (const char *q = ctx; *q; q++) { if (*q == 'm') useM = 1; else if (*q == 'a') useA = 1; else if (*q != '0') CT[NC++] = *q; }
  for (int i = 0; i < NC; i++) T[i] = malloc(sizeof(U32) * TS);
  if (useM) MT = malloc(sizeof(U32) * TS);
  FILE *f = fopen(argv[3], "rb"); FILE *bf = fopen(argv[4], "rb"); long lo = atol(argv[5]), hi = atol(argv[6]);
  FILE *of = NULL; if (mode == 'e') of = fopen(argv[7], "wb"); if (mode == 'd') of = fopen(argv[7], "rb");
  U64 total = 0; long bad = 0;
  for (long b = lo; b < hi; b++) {
    U64 ol[2]; fseeko(bf, b * 16, SEEK_SET); if (fread(ol, 8, 2, bf) != 2) return 2;
    unsigned char *src = malloc(ol[1]); fseeko(f, ol[0], SEEK_SET); if (fread(src, 1, ol[1], f) != ol[1]) return 3;
    buf = malloc(ol[1] + 8); blen = ol[1]; pos = 0; reset(); bytectx();
    if (mode == 'c' || mode == 'e') {
      on = 0; x1 = 0; x2 = 0xffffffff;
      for (U32 i = 0; i < blen; i++) { int c = src[i]; for (int k = 7; k >= 0; k--) { int y = (c >> k) & 1; int p = predict(); enc(y, p); update(y, p); } }
      for (int k = 0; k < 4; k++) { putb(x1 >> 24); x1 <<= 8; }
      total += on + 4;
      if (mode == 'e') { U32 L = on; fwrite(&L, 4, 1, of); fwrite(ob, 1, on, of); }
    } else {
      U32 L; if (fread(&L, 4, 1, of) != 1) return 4; ib = realloc(ib, L + 4); in_ = fread(ib, 1, L, of); ip = 0;
      x1 = 0; x2 = 0xffffffff; xx = 0; for (int k = 0; k < 4; k++) xx = (xx << 8) | getb();
      for (U32 i = 0; i < blen; i++) { for (int k = 0; k < 8; k++) { int p = predict(); int y = dec(p); update(y, p); } if (buf[i] != src[i]) { bad++; break; } }
      total += L + 4;
    }
    free(src); free(buf);
  }
  printf("%llu %ld\n", (unsigned long long)total, bad);
  return 0;
}
