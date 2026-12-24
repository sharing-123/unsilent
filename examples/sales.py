import unsilent.auto

import pandas as pd
import statsmodels.formula.api as smf

sales = pd.DataFrame({
    "city": ["Bandung", "Bandung", None, "Medan", None],
    "date": ["03/04/2024", "05/04/2024", "06/04/2024", "07/04/2024", "08/04/2024"],
    "price": ["10", "12", "1,200", "9", "11"],
    "ads": [1.0, 2.0, 3.0, None, 5.0],
})
sales["date"] = pd.to_datetime(sales["date"])
sales["price"] = pd.to_numeric(sales["price"], errors="coerce")
by_city = sales.groupby("city")["ads"].sum()
model = smf.ols("price ~ ads", sales).fit()
