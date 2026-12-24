import unsilent.auto

import pandas as pd

price = pd.Series(["10", "1,200", "n/a", "$15"], name="price")
price.astype(float)
