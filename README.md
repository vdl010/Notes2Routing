# notes2routing

Turns messy work notes into checked routings (work plans) for SAP PP. The example factory makes copper tubes. All data is made up.

I added the copper tube example explicitly for the job posting I am applying to.

```
notes (.txt) -> SQLite -> checks -> routing -> SAP PP
                                 -> make and buy plan
```

## Where SAP comes in

| Part | Where |
| --- | --- |
| Builds routing for `API_PRODUCTION_ROUTING` (OData V2) | this tool |
| Sends routing to SAP | this tool, `--send` |
| Materials and work centers | you, by hand in SAP |
| Material planning (MRP) | SAP; the tool has a small stand-in |

The field names come from SAP's published package `@sap/cloud-sdk-vdm-production-routing-service` 2.1.0. `--send` is tested against a fake only, not a real SAP system.

## Run

Python 3.9 or newer, no installs.

```sh
python3 -m notes2routing
python3 -m unittest discover -s tests -t .
```

The first command writes `out/report.md`, `out/routings.json` and `out/factory.db`.

## Send to SAP

1. In SAP, create the products `TUBE-15-SOFT` and `TUBE-22-HARD` and the four work centers in plant `1010`.
2. Put each work center's internal ID (table `CRHD`, field `OBJID`) into `data/work_centers.csv`.
3. Set the sign-in and send:

```sh
export SAP_URL=https://your-sap-host:44301
export SAP_USER=your-user
read -rs SAP_PASSWORD && export SAP_PASSWORD
export SAP_CLIENT=100
python3 -m notes2routing --send
```

If the system has its own certificate, set `SAP_CA_FILE` to its file. Each run creates new routings, so send once.

## Input

A work note, one step per line:

```
press ~0.2 min/pc, setup 45 min (die change!)
then drawbench: 1,5 min pro Stk. 20min setup
anneal in furnace - 1h setup / 40 sec per piece
cut on saw, setup 10 min, 30 s/pc
```

The other inputs are CSV files in `data/`: work centers and the words that name them, products and their required steps, bill of materials, stock and demand.

## Checks

| Check | Example |
| --- | --- |
| Unknown machine | `polish 1 min/pc` |
| Missing time | `time per tube ??` |
| Missing step | soft tube without annealing |
| Wrong order | sawing before extrusion |

A product with a problem gets no routing and no production order.

## Limits

- The stand-in planning assumes one 8-hour shift, Monday to Friday, with no holidays and no machine queues.
