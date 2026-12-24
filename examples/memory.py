import unsilent.auto

import pandas as pd

orders = pd.DataFrame({"customer": ["unknown"] * 300_000 + ["ana", "budi"]})
visits = pd.DataFrame({"customer": ["unknown"] * 300_000 + ["ana", "citra"]})
orders.merge(visits, on="customer")
