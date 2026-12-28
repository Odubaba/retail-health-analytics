"""Audit, then answer the four commercial questions. Run from the project root."""
import pandas as pd, numpy as np, pyreadr, rdata, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

t = pyreadr.read_r("data/raw/transactions.rds")[None]
p = rdata.read_rda("data/raw/products.rda")["products"]
assert p.product_id.is_unique
d = t.merge(p.astype({"brand": "object"}), on="product_id", how="left", validate="m:1")
assert len(d) == len(t)

SEG = {
 "OTC medicines & first aid": ["ANALGESICS","COLD AND FLU","SINUS AND ALLERGY","ANTACIDS","LAXATIVES",
    "EYE AND EAR CARE PRODUCTS","FIRST AID PRODUCTS","SMOKING CESSATIONS","FOOT CARE PRODUCTS"],
 "Vitamins & diet aids": ["VITAMINS","DIETARY AID PRODUCTS"],
 "Personal care": ["ORAL HYGIENE PRODUCTS","FEMININE HYGIENE","ADULT INCONTINENCE","DEODORANTS","SOAP - LIQUID & BAR",
    "HAND/BODY/FACIAL PRODUCTS","HAIR CARE PRODUCTS","SHAVING CARE PRODUCTS","SUNTAN","FAMILY PLANNING"],
 "Baby care": ["DIAPERS & DISPOSABLES","INFANT FORMULA","BABY HBC","BABY FOODS","INFANT CARE PRODUCTS"],
}
lookup = {c: s for s, cs in SEG.items() for c in cs}
missing = set(lookup) - set(d.product_category.dropna())
assert not missing, missing
nonmerch = d.product_category.isin(["COUPON/MISC ITEMS", "FUEL"])
checks = {
 "line items": len(d), "households": d.household_id.nunique(), "baskets": d.basket_id.nunique(),
 "stores": d.store_id.nunique(), "exact duplicate rows": int(t.duplicated().sum()),
 "lines with zero or negative sales": int((d.sales_value <= 0).sum()),
 "lines with zero quantity": int((d.quantity <= 0).sum()),
 "lines without category": int(d.product_category.isna().sum()),
 "total sales value": round(d.sales_value.sum(), 2),
 "fuel/coupon/misc sales excluded": round(d.sales_value[nonmerch].sum(), 2),
 "share of all units on fuel/coupon/misc lines": round(d.quantity[nonmerch].sum()/d.quantity.sum(), 4),
}
# Weeks 2-53 = 52 weeks (week 1 is a 2-day stub); week 53 is slightly short.
m = d[~nonmerch & d.week.between(2, 53) & (d.sales_value > 0)].copy()
checks["merchandise sales analysed"] = round(m.sales_value.sum(), 2)
m["half"] = np.where(m.week <= 27, "H1", "H2")
m["period"] = (m.week - 2)//4 + 1
m["segment"] = m.product_category.map(lookup)
h = m[m.segment.notna()]
checks["consumer health sales"] = round(h.sales_value.sum(), 2)
pd.Series(checks).to_csv("outputs/data_quality.csv", header=["value"])

def save(x, name): x.round(4).to_csv(f"outputs/{name}.csv"); print(f"\n== {name}\n{x.round(3).to_string()}")
print(pd.Series(checks).to_string())

households = np.sort(m.household_id.unique()); N = len(households)
rng = np.random.default_rng(42)
W = rng.multinomial(N, np.ones(N)/N, size=2000)   # bootstrap whole households
def growth(x):
    a = x.pivot_table(index="household_id", columns="half", values="sales_value", aggfunc="sum")
    a = a.reindex(index=households, columns=["H1","H2"]).fillna(0).to_numpy()
    s = W @ a; boot = s[:,1]/s[:,0]-1
    return pd.Series({"H1": a[:,0].sum(), "H2": a[:,1].sum(), "growth": a[:,1].sum()/a[:,0].sum()-1,
                      "ci_low": np.quantile(boot,.025), "ci_high": np.quantile(boot,.975)})

# Q1: what sells
def mix(keys):
    g = h.groupby(keys).agg(sales=("sales_value","sum"), households=("household_id","nunique"))
    g["share_of_health"] = g.sales/h.sales_value.sum(); g["penetration"] = g.households/N
    return g.sort_values("sales", ascending=False)
save(mix("segment"), "q1_segments"); cats = mix("product_category"); save(cats, "q1_categories")
save(mix(["product_id","product_category","product_type"]).head(15), "q1_top_products")

# Q2: how sales change
save(m.assign(health=h.sales_value).groupby("period")[["sales_value","health"]].sum(), "q2_periods")
ch = pd.DataFrame({"All merchandise": growth(m), "Consumer health": growth(h),
                   **{s: growth(h[h.segment==s]) for s in SEG}}).T
save(ch, "q2_half_growth")
def drivers(x):
    g = x.groupby("half").agg(sales=("sales_value","sum"), households=("household_id","nunique"), trips=("basket_id","nunique"))
    g["trips_per_household"] = g.trips/g.households; g["spend_per_trip"] = g.sales/g.trips
    return g
save(drivers(h), "q2_health_drivers")
spend = h.groupby("household_id").sales_value.sum()
top = spend[spend >= spend.quantile(.99)].index
save(pd.DataFrame({"excluding top 1% of health spenders": growth(h[~h.household_id.isin(top)]),
                   "excluding weeks 52-53": growth(h[~h.week.isin([26,27,52,53])])}).T, "q2_sensitivity")

# Q3: who returns
def retention(key):
    u = h[[ "household_id", key, "half"]].drop_duplicates()
    a = u[u.half=="H1"].merge(u[u.half=="H2"], on=["household_id",key], how="left", suffixes=("","_2"))
    return a.groupby(key).half_2.agg(H1_buyers="size", returned=lambda s: s.notna().sum(), rate=lambda s: s.notna().mean())
save(retention("segment"), "q3_retention_segment")
save(retention("product_category").query("H1_buyers>=100").sort_values("rate"), "q3_retention_category")
trips = h.groupby("household_id").basket_id.nunique()
band = pd.cut(trips, [0,3,11,25,10**6], labels=["1-3","4-11","12-25","26+"])
b = pd.DataFrame({"band": band, "sales": spend}).groupby("band", observed=False).agg(households=("sales","size"), sales=("sales","sum"))
b["share_households"] = b.households/b.households.sum(); b["share_sales"] = b.sales/b.sales.sum()
save(b, "q3_frequency_bands")

# Q4: screen categories for opportunity
r = retention("product_category")
scr = pd.DataFrame({c: growth(h[h.product_category==c]) for c in cats[cats.households>=300].index}).T
scr["penetration"] = cats.penetration; scr["return_rate"] = r.rate
own = h[h.brand=="Private"].groupby("product_category").sales_value.sum()
scr["own_brand_share"] = own/cats.sales
save(scr.sort_values("growth", ascending=False), "q4_category_screen")
# Cross-category: compare within equal-sized spend groups, so big shoppers do not fake an affinity
tier = pd.qcut(m.groupby("household_id").sales_value.sum(), 5, labels=[1,2,3,4,5])
has = lambda c: pd.Series(tier.index.isin(h[h.product_category.isin(c)].household_id), index=tier.index)
rows = []
for a, bb in [("COLD AND FLU","VITAMINS"),("ANALGESICS","VITAMINS"),("ORAL HYGIENE PRODUCTS","VITAMINS")]:
    x, y = has([a]), has([bb])
    z = pd.DataFrame({"x": x, "y": y, "tier": tier}).groupby(["tier","x"], observed=True).y.mean().unstack()
    w = x.groupby(tier, observed=True).sum()
    rows.append({"pair": f"{a} -> {bb}", "raw_gap": y[x].mean()-y[~x].mean(), "gap_same_spend": ((z[True]-z[False])*w).sum()/w.sum()})
save(pd.DataFrame(rows).set_index("pair"), "q4_cross_category")

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False})
def fig(name): plt.tight_layout(); plt.savefig(f"outputs/{name}.png", dpi=140); plt.close()
cats.head(10).sales[::-1].plot.barh(figsize=(8,4.5)); plt.title("Top consumer health categories, sales ($)"); plt.ylabel(""); fig("fig1_categories")
h.groupby("period").sales_value.sum().plot(figsize=(8,3.5), marker="o"); plt.ylim(0); plt.title("Consumer health sales by 4-week period ($)"); fig("fig2_trend")
y = np.arange(len(ch)); plt.figure(figsize=(8,3.8))
plt.errorbar(ch.growth*100, y, xerr=[(ch.growth-ch.ci_low)*100, (ch.ci_high-ch.growth)*100], fmt="o", capsize=3)
plt.axvline(0, color="grey", lw=1); plt.yticks(y, ch.index); plt.title("H2 vs H1 sales change (%), 95% interval"); fig("fig3_growth")

# Diagnose the one segment that fell
x = h[h.segment=="Vitamins & diet aids"]
save(x.pivot_table(index="product_type", columns="half", values="sales_value", aggfunc="sum").fillna(0)
      .assign(change=lambda a: a.H2-a.H1).sort_values("change").head(8), "q4_vitamin_diet_decline")
z = x.groupby("half").agg(sales=("sales_value","sum"), households=("household_id","nunique"),
     lines=("sales_value","size"), loyalty_discount=("retail_disc","sum"))
z["sales_per_line"] = z.sales/z.lines; z["discount_rate"] = z.loyalty_discount/(z.sales+z.loyalty_discount)
save(z, "q4_vitamin_diet_drivers")

# Size a randomised test: households active in H1 with no vitamin/diet purchase then
vh1 = set(x[x.half=="H1"].household_id); eligible = [i for i in m[m.half=="H1"].household_id.unique() if i not in vh1]
new = x[(x.half=="H2") & x.household_id.isin(eligible)]
base = new.household_id.nunique()/len(eligible)
save(pd.DataFrame({"value":[len(eligible), base, 2.8*np.sqrt(2*base*(1-base)/(len(eligible)/2)),
     new.sales_value.sum()/new.household_id.nunique()]},
     index=["eligible_households","baseline_H2_trial_rate","min_detectable_lift","spend_per_new_buyer"]), "q4_test_design")
