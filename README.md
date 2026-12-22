# Corgi Astronaut Slurping Ramen in Zero Gravity

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/bintangjayamanukan-ui/makefun-corgi-ramen-20261222/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/bintangjayamanukan-ui/makefun-corgi-ramen-20261222/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

Entry for the [make.fun bounty](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8):
one original picture of a cheerful corgi in a tiny astronaut spacesuit,
floating in zero gravity beside a porthole overlooking Earth while it
slurps instant ramen with chopsticks — noodles, broth droplets, peas and
a narutomaki slice all escaping into weightlessness.

## How it works

`main.py` is a pure-stdlib procedural illustrator (Python 3.13, no
dependencies). It contains a tiny rasterizer — ellipses, polygons, thick
curves, a porthole clip circle, and a 5x7 bitmap font for the signs —
rendering at 2x supersampling and box-downsampling for anti-aliasing,
then writes a 1024x1024 PNG to `/output/entry.png`.

Run it with:

```sh
python3 -P -s main.py
```

## License

MIT — see [LICENSE](LICENSE).
