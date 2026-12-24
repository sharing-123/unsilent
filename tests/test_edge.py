"""Unusual but valid calls: same outcome with and without unsilent, and no check may crash."""
import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
import statsmodels.formula.api as smf
from sklearn.linear_model import LogisticRegression as LR

import unsilent
from unsilent import memory

rng = np.random.default_rng(0)
df=pd.DataFrame({"a":["x",None,"y","x"],"b":[1,1,2,np.nan],"t":pd.to_datetime(["2024-01-01",None,"2024-01-02","2024-01-02"])})
mi=pd.DataFrame(rng.normal(size=(4,2)),columns=pd.MultiIndex.from_tuples([("p","q"),("p","r")]))
dup=pd.DataFrame([[1,2],[3,4]],columns=["k","k"])
CASES = dict(
 g_cat=lambda:df.assign(a=df.a.astype("category")).groupby("a",observed=True).size(),
 g_level=lambda:df.set_index("a").groupby(level=0).size(),
 g_grouper=lambda:df.groupby(pd.Grouper(key="t",freq="D")).size(),
 g_mi=lambda:mi.groupby(("p","q")).size(), g_array=lambda:df.groupby(df.a.to_numpy()).size(), g_dict=lambda:df.groupby({0:1,1:1}).size(),
 g_dup=lambda:dup.groupby(level=0).size(), vc_sub=lambda:df.value_counts(subset=["a"]), vc_str=lambda:df.value_counts(subset="a"),
 vc_mi=lambda:mi.value_counts(), m_series=lambda:df.merge(pd.Series([1,2],name="b"),on="b"), m_multi=lambda:df.merge(df,on=["a","t"]),
 m_level=lambda:df.set_index("a").merge(df,on="a"), m_arr=lambda:df.merge(df,left_on=np.arange(4),right_on=np.arange(4)),
 m_dt=lambda:df.merge(df,on="t"), m_empty=lambda:df.iloc[:0].merge(df,on="a"), m_mi=lambda:mi.merge(mi),
 s_bool=lambda:pd.Series([True]).sum(), s_ax1=lambda:df[["b"]].sum(axis=1), s_empty=lambda:pd.DataFrame().sum(), s_td=lambda:pd.Series(pd.to_timedelta([None,None])).sum(),
 c_one=lambda:df[["b"]].corr(), c_mi=lambda:mi.corr(), c_dup=lambda:dup.corr(), c_empty=lambda:pd.DataFrame().corr(),
 p_none=lambda:df.pivot_table(index="a",values="b"), p_grouper=lambda:df.pivot_table(index=pd.Grouper(key="t",freq="D"),values="b"),
 n_idx=lambda:pd.to_numeric(pd.Index(["1","z"]),errors="coerce"), n_arr=lambda:pd.to_numeric(np.array(["1","z"],object),errors="coerce"),
 d_tuple=lambda:pd.to_datetime(("01/02/2024",)), d_scalar=lambda:pd.to_datetime("01/02/2024"), d_none=lambda:pd.to_datetime(None), d_frame=lambda:pd.to_datetime(pd.DataFrame({"year":[2024],"month":[1],"day":[2]})), d_int=lambda:pd.to_datetime([1,2]), d_cat=lambda:pd.to_datetime(pd.Series(["01/02/2024"]).astype("category")),
 a_str=lambda:pd.Series(["a","b"])+pd.Series(["c"],index=[1]), a_mixed=lambda:pd.Series([1],index=["q"])+pd.Series([1],index=[0]), a_frame=lambda:pd.Series([1,2])+dup, a_dupidx=lambda:pd.Series([1,2],index=[0,0])+pd.Series([1],index=[0]),
 t_2d=lambda:st.ttest_ind(rng.normal(size=(9,2)),rng.normal(size=(9,2))), t_nan=lambda:st.ttest_ind([1,np.nan,2],[1,2,3]), t_list=lambda:st.ttest_ind([1,2,3],[1,2,9]),
 sm_logit=lambda:smf.logit("y~x",pd.DataFrame({"y":[0,1,0,1,None],"x":[1,2,3,4,5]})), sm_mixed=lambda:smf.mixedlm("y~x",pd.DataFrame({"y":rng.normal(size=8),"x":rng.normal(size=8),"g":[1,1,2,2,3,3,4,4]}),groups="g"), sm_dict=lambda:smf.ols("y~x",{"y":[1,2,3],"x":[1,2,4]}), sm_sub=lambda:smf.ols("y~x",pd.DataFrame({"y":[1,2,3,None],"x":[1,2,4,1]}),subset=[0,1,2]),
 lr_multi=lambda:LR().fit(rng.normal(size=(60,2)),np.arange(60)%3), lr_none=lambda:LR(C=np.inf).fit([[0],[1],[2],[3]],[0,1,0,1]), lr_sep=lambda:LR().fit([[0],[1],[2],[3]],[0,0,1,1]), lr_str=lambda:LR().fit(pd.DataFrame({"x":[0,1,2,3]}),["n","y","n","y"]),
 e_mixed=lambda:pd.Series([1,"a",None,[2]]).astype(float), e_empty=lambda:pd.Series([],dtype=object).astype(int), e_cat=lambda:pd.Series(["a","1"]).astype("category").astype(float), e_dup=lambda:pd.DataFrame([["1","x"]],columns=["k","k"]).astype(float),
 e_inf=lambda:pd.Series([1.5,np.inf]).astype(int), e_bytes=lambda:pd.Series([b"1",b"x"]).astype(float), e_date=lambda:df.t.astype(float), e_ext=lambda:pd.Series(["1","x"],dtype="string").astype("Int64"),
 e_getmi=lambda:mi["zz"], e_getint=lambda:df[0], e_gettup=lambda:df[("a","q")], e_getempty=lambda:pd.DataFrame()["x"], e_getlist=lambda:df[["a",3]], e_getnat=lambda:df[None], e_intcol=lambda:pd.DataFrame({1:[1]})["1"],
 e_droprow=lambda:df.drop("zz"), e_dropax=lambda:df.drop("zz",axis=1), e_setix=lambda:df.set_index(["a","zz"]), e_level=lambda:df.groupby(level="zz"),
 e_mergeon=lambda:df.merge(df,on="zz"), e_mergeemp=lambda:df.iloc[:0].merge(pd.DataFrame({"b":["1"]}),on="b"), e_mergenull=lambda:df.merge(pd.DataFrame({"b":["1",None]}),on="b"), e_mergenone=lambda:mi.merge(df), e_mergeval=lambda:df.merge(df,on="b",validate="m:1"), e_mergeix=lambda:df.merge(df,left_index=True,right_on="b",validate="1:1"),
 e_dt=lambda:pd.to_datetime(["x"]), e_dtfmt=lambda:pd.to_datetime(["2024-01-01","1/2/2024"],format="%Y-%m-%d"), e_dtoob=lambda:pd.to_datetime(["9999-01-01","0001-01-01"]), e_num=lambda:pd.to_numeric(np.array(["1","x"],object)), e_numlist=lambda:pd.to_numeric(["1","x"]),
 e_mulstr=lambda:pd.Series(["a","b"])*1.5, e_addstr=lambda:pd.Series(["1","2"])+1, e_meanobj=lambda:pd.Series([{},1]).mean(), e_subdate=lambda:df.t-1.5,
 e_lrshape=lambda:LR().fit(df[["b"]].fillna(0),[1]), e_lrkw=lambda:LR().fit(X=df[["b"]],y=[0,1,0,1]), e_lrdup=lambda:LR().fit(pd.DataFrame([[1,None],[2,3]],columns=["k","k"]),[0,1]),
 j_plain=lambda:df.join(df,rsuffix="r"), j_on=lambda:df.join(df.set_index("a"),on="a",rsuffix="r"), j_list=lambda:df[["a"]].join([df[["b"]],df[["t"]]]), j_ser=lambda:df.join(pd.Series([1,2],name="q")), m_semi=lambda:df.merge(df,on="a",how="left_anti"),
 pv=lambda:df.dropna().pivot(index="a",columns="b",values="t"), pv_size=lambda:df.pivot_table(index=["a"],columns=["b"],aggfunc="size"), pv_vals=lambda:df.assign(v=1).pivot_table(index="a",columns="b",values=["v"]),
 gd=lambda:pd.get_dummies(df), gd_cols=lambda:pd.get_dummies(df,columns=["a"],dtype=float), gd_list=lambda:pd.get_dummies(["a","b"]), gd_num=lambda:pd.get_dummies(df[["b"]]),
)


@pytest.fixture(params=["normal", "guards run in full"], autouse=True)
def memory_state(request, monkeypatch):
    """Second mode: no free memory, but stopping is disabled, so every guard computes its prediction."""
    if request.param != "normal":
        monkeypatch.setattr(memory, "available_bytes", lambda: 0)
        monkeypatch.setattr(memory, "stop_if_too_big", lambda *a: None)


def outcome(case):
    try:
        case()
        return "ok"
    except Exception as error:
        return type(error).__name__


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("name", CASES)
def test_same_outcome(name):
    plain = outcome(CASES[name])
    unsilent.clear()
    unsilent.start()
    try:
        assert outcome(CASES[name]) == plain
        assert unsilent.failures() == []
        assert all(f.file == __file__ for f in unsilent.findings())
    finally:
        unsilent.stop()
        unsilent.clear()
