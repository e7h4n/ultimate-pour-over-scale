// Local electrostatic sensitivity model (dimensions in um). Finite volume on
// an edge-conforming grid. Back plane at z=-80; other boundaries insulating.
// Only the exposed rectangular pads are included; no solder, plugs or tracks.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <vector>
using namespace std;
struct Pad {
  string name;
  int l, r, t, b;
};
struct Axis {
  vector<double> x, lo, hi, vol;
  Axis(vector<int> boundaries, int h) {
    sort(boundaries.begin(), boundaries.end());
    x.push_back(boundaries[0]);
    for (int b : boundaries) {
      double a = x.back();
      int n = ceil((b - a) / h);
      for (int j = 1; j <= n; j++)
        x.push_back(a + (b - a) * j / n);
    }
    for (int i = 0; i < (int)x.size(); ++i) {
      double a = i ? x[i] - x[i - 1] : 0,
             b = i + 1 < (int)x.size() ? x[i + 1] - x[i] : 0;
      vol.push_back((a + b) * .5);
      lo.push_back(a ? 1 / a : 0);
      hi.push_back(b ? 1 / b : 0);
    }
  }
};
int main(int argc, char **argv) {
  assert(argc == 5 || argc == 6);
  ifstream file(argv[1]);
  int h = stoi(argv[2]);
  double top = stod(argv[3]);
  int shift = stoi(argv[4]);
  vector<int> xs{6800, 14100}, ys{3700, 7500 + shift};
  Pad p;
  vector<Pad> pads;
  while (file >> p.name >> p.l >> p.r >> p.t >> p.b) {
    if (p.t > 5900) {
      p.t += shift;
      p.b += shift;
    }
    xs.push_back(p.l);
    xs.push_back(p.r);
    ys.push_back(p.t);
    ys.push_back(p.b);
    pads.push_back(p);
  }
  assert(pads.size() == 12);
  Axis x(xs, h), y(ys, h), z({-80, 0, 35, 55, 100, 200, 350, 550, 800}, h);
  int nx = x.x.size(), ny = y.x.size(), nz = z.x.size(), plane = nx * ny,
      n = plane * nz;
  // Link conductance per face. Relative permittivity of the volume below,
  // between and above pads. top=1 air gap or 3.5 mask up to z=55.
  auto eps = [&](double d) { return d < 0 ? 4.15 : d < 55 ? top : 1.; };
  vector<int> pad(n, -1);
  struct Node {
    int i;
    double w[6];
    double inv;
  };
  vector<Node> nodes;
  int stride[6] = {-1, 1, -nx, nx, -plane, plane};
  vector<double> v(n + 2 * plane);
  double *a = v.data() + plane;
  for (int k = 1; k < nz; k++)
    for (int j = 0; j < ny; j++)
      for (int i = 0; i < nx; i++) {
        int index = i + nx * j + plane * k;
        double zz = z.x[k];
        if (zz >= 0 && zz <= 35)
          for (int m = 0; m < (int)pads.size(); m++) {
            auto &b = pads[m];
            if (x.x[i] >= b.l && x.x[i] <= b.r && y.x[j] >= b.t &&
                y.x[j] <= b.b)
              pad[index] = m;
          }
        double below = eps(zz - .01), above = eps(zz + .01);
        double vert = (below / z.lo[k] + (z.hi[k] ? above / z.hi[k] : 0)) * .5;
        double area = x.vol[i] * y.vol[j];
        Node o{index,
               {x.lo[i] * y.vol[j] * vert, x.hi[i] * y.vol[j] * vert,
                y.lo[j] * x.vol[i] * vert, y.hi[j] * x.vol[i] * vert,
                z.lo[k] * area * below, z.hi[k] * area * above},
               0};
        double sum = 0;
        for (auto b : o.w)
          sum += b;
        o.inv = 1 / sum;
        nodes.push_back(o);
      }
  cerr << h << " um, " << n << " nodes\n";
  for (string src : {"USB_DP", "USB_DM", "VBUS"}) {
    if (argc==6 && src!=argv[5]) continue;
    fill(v.begin(), v.end(), 0.0);
    for (int u = 0; u < n; u++)
      if (pad[u] >= 0)
        a[u] = pads[pad[u]].name == src;
    double omega = h >= 40 ? 1.72 : h >= 25 ? 1.82 : 1.87;
    int iter = 0;
    for (;;) {
      double delta = 0;
      for (auto &o : nodes) {
        int i = o.i;
        if (pad[i] >= 0)
          continue;
        double b = 0;
        for (int j = 0; j < 6; j++)
          b += o.w[j] * a[i + stride[j]];
        double d = omega * (b * o.inv - a[i]);
        a[i] += d;
        delta = max(delta, abs(d));
      }
      if (delta < 2e-6)
        break;
      if (++iter > 2400)
        return 1;
    }
    map<string, double> c;
    for (auto &o : nodes) {
      int i = o.i;
      if (pad[i] < 0)
        continue;
      double q = 0;
      for (int j = 0; j < 6; j++)
        q += o.w[j] * (a[i + stride[j]] - a[i]);
      c[pads[pad[i]].name] += q * .0088541878128; // eps0 * um in fF
    }
    for (string s : {"P1", "N1", "INP1", "INN1"})
      cout << h << "," << top << "," << shift << "," << src << "," << s << ","
           << c[s] << "," << iter << endl;
  }
}
