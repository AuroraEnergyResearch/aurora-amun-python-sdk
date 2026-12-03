---
title: Full-horizon valuations and loss files
---

A valuation can model production over its **full forecast horizon** rather than repeating a single typical year, and can apply **time-varying losses** from an uploaded Excel loss file (a filled-in Amun Loss Template) instead of the static scalar losses.

:::note
Full-horizon mode is not supported for historic scenarios, scenarios with weather years, or the uploaded generation wind types. Loss files require full-horizon mode. The scenario must cover whole months between 01/2019 and 12/2070.
:::

Runnable versions of these examples are in the `examples/` folder of the [Amun Python SDK repository](https://github.com/AuroraEnergyResearch/aurora-amun-python-sdk): `NEW_download_loss_template.py`, `NEW_upload_loss_file.py`, `NEW_list_loss_files.py`, `NEW_run_full_horizon_valuation.py`, `NEW_download_valuation_outputs.py`, `NEW_download_full_horizon_files.py` and `NEW_visualise_full_horizon_losses.py`.

### Download the Amun Loss Template

```python
from aurora.amun.client.session import AmunSession

session = AmunSession()
session.download_loss_template("Amun Loss Template.xlsx")
```

Fill in the workbook with your time-varying losses.

### Upload a loss file

```python
loss_file = session.upload_loss_file("Amun Loss Template.xlsx", "My loss file")
print(loss_file["id"])

# List or delete loss files
session.get_loss_files()
# session.delete_loss_file(loss_file["id"])  # valuations using it can no longer run
```

The loss file's content is checked when a valuation using it runs, so a problem in the workbook shows up as a valuation error.

### Create a full-horizon valuation using the loss file

```python
valuation = session.create_valuation({
    "windType": "era5",
    "name": "Full horizon wind farm",
    "description": "Created by Api",
    "longitude": "9",
    "latitude": "51",
    "turbineModelId": turbine_id,
    "numberOfTurbines": 10,
    "hubHeight": 90,
    "scenarioId": scenario_id,
    "fullHorizonMode": True,
    "lossSource": "template",
    "lossFileId": loss_file["id"],
})
```

### Download the outputs

The JSON output and the Excel databook are downloaded as usual. Requesting them runs the valuation. When a loss file is used, the typical-year hourly and granular data are not included.

```python
session.get_valuation_results(valuation["id"], format="json", should_return_hourly_data=False,
                              save_to="out/valuation.json")
session.get_valuation_results(valuation["id"], format="excel", should_return_hourly_data=False,
                              save_to="out/valuation.xlsx")
```

### Download the additional full-horizon files

Once the valuation has been calculated, you can download the files produced by the wind output model: `site_out_granular.csv`, `site_out_hourly.csv`, `central_year_hourly.csv`, `central_year_granular.csv` and, when a loss file is used, `loss_schedule.csv`. The production CSVs have two header rows; the second holds the units.

```python
files = session.get_valuation_files(valuation["id"])  # [{"name": ..., "s3link": ...}], links valid for 90 seconds
session.download_valuation_files(valuation["id"], "out/full_horizon")
```
