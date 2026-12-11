# SelvageMill

## Run locally with Python 3.11

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
python3 -m selvagemill demo
python3 -m selvagemill bench --size 256
python3 -m selvagemill fault-replay --cases 12 --seed 307
```

## Send a work sheet to the fixture

```sh
python3 -m selvagemill open @examples/roll.json
python3 -m selvagemill scan @examples/scan.json
python3 -m selvagemill issue '{"stock":"heather","ticket":"front"}' --out front.cut
python3 -m selvagemill inspect front.cut
```

Use the returned file SHA-256 with `seat` and `feed`. The read-only `inspect` command works at a bench that only has the exported sheet. [Commands and receipts](docs/SPEC.md) describe the inputs and outputs.

## Optional container

```sh
docker compose up --build
```
