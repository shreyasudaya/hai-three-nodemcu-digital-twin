# C-Town source record

Retrieved 2026-12-18 from the [official BATADAL data page](https://www.batadal.net/data.html). The site describes the normal training data as a one-year simulation released 2016-11-20, the partly labelled attack training data as a roughly six-month release from 2016-11-28, and the originally unlabelled three-month test data as released 2017-02-20. Its footer states [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute the BATADAL team and cite Taormina et al., *The Battle Of The Attack Detection Algorithms: Disclosing Cyber Attacks On Water Distribution Networks*, JWRPM 144(8), 2018. The source site does not assign a semantic version to the INP or CSV files; the hashes below identify this exact download. Upstream content may change.

| Local file | Official URL | SHA-256 |
|---|---|---|
| `data/CTOWN.INP` | https://www.batadal.net/data/CTOWN.INP | `9198b0bb43f551b29bfb550e206ff95f1df220118fc0068c7f130cec78d58d9e` |
| `data/BATADAL_dataset03.csv` (normal) | https://www.batadal.net/data/BATADAL_dataset03.csv | `8ca6cb851242254d2605b5a53ba3ba5009e2213a545d65396615f1ce0b426e1b` |
| `data/BATADAL_dataset04.csv` (partly labelled attacks) | https://www.batadal.net/data/BATADAL_dataset04.csv | `4746beab2cfcdb5e68c7fa197a7522aecb70189d61dcc3eb1f870d2ce387068b` |
| `data/BATADAL_test_dataset.zip` (originally unlabelled test CSV) | https://www.batadal.net/data/BATADAL_test_dataset.zip | `27e4a15eca583fca8bf133360866189f50af982899ad18b66dff70fb78d1a6fa` |

`wntr==1.5.0` is from [USEPA/WNTR](https://github.com/USEPA/WNTR); its [license](https://github.com/USEPA/WNTR/blob/main/LICENSE.md) is Revised BSD. The simulator uses its bundled EPANET 2.2 toolkit. Python 3.13.18, NumPy 2.5.5, pandas 3.1.2, SciPy 1.18.1, `six==1.17.0`, and `paho-mqtt==2.2.0` were used for the saved pilot.

The official historical datasets are **not** inputs to the hydraulic pilot. `CTOWN.INP` supplies network topology, patterns, and controls. The pilot generates its own bias, delivery loss, and demand disturbance. Loading the model does not recreate any historical BATADAL attack trace or validate the historical labels.

Verify the copies: `sha256sum ctown/data/*` from the repository root.
