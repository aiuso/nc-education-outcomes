"""How much of the variation in pay, debt and debt-to-earnings is explained by major vs school?
Input: the Tableau export (sql/export_debt_vs_earnings.sql), one row per NC bachelor's program.
Method: OLS with dummy variables; reports R-squared and adjusted R-squared (penalises the
number of categories, so 139 majors vs 54 schools compare fairly).
Run: python -I scripts/variance_decomp.py path/to/debt_vs_earnings.csv
"""
import sys
import numpy as np
import pandas as pd

d = pd.read_csv(sys.argv[1]).dropna(subset=["debt_to_earnings_4yr", "earn_mdn_4yr", "debt_median"])

def r2(y, cols):
    X = pd.get_dummies(d[cols].astype(str), drop_first=True).astype(float)
    X.insert(0, "const", 1.0)
    b, *_ = np.linalg.lstsq(X.values, y, rcond=None)
    res = y - X.values @ b
    n, k = X.shape
    r = 1 - res.var() / y.var()
    return round(r, 3), round(1 - (1 - r) * (n - 1) / (n - k), 3)

for name, y in [("log earnings (4 yr)", np.log(d.earn_mdn_4yr.values)),
                ("log debt", np.log(d.debt_median.values)),
                ("debt-to-earnings", d.debt_to_earnings_4yr.values)]:
    print(f"{name:22s} major R2/adj={r2(y, ['major'])}  school R2/adj={r2(y, ['school'])}  both={r2(y, ['major', 'school'])}")
