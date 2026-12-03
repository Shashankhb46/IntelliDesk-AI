from pathlib import Path
import json, joblib, pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, classification_report, roc_auc_score

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"/"synthetic_complaints.csv"
OUT=ROOT/"ml"; OUT.mkdir(exist_ok=True)
df=pd.read_csv(DATA)

X_train,X_test,y_train,y_test=train_test_split(df.text,df.category,test_size=.2,random_state=42,stratify=df.category)
clf=Pipeline([("tfidf",TfidfVectorizer(ngram_range=(1,2),max_features=12000,stop_words="english",sublinear_tf=True)),
              ("model",LogisticRegression(max_iter=1000,class_weight="balanced"))])
clf.fit(X_train,y_train)
pred=clf.predict(X_test)
joblib.dump(clf,OUT/"category_model.joblib")
report=classification_report(y_test,pred,output_dict=True,zero_division=0)

sev_map={"Low":0,"Medium":1,"High":2,"Critical":3}
X=df[["severity","workload","remaining_minutes"]].copy()
X["severity"]=X.severity.map(sev_map)
X_train2,X_test2,y_train2,y_test2=train_test_split(X,df.breached,test_size=.2,random_state=42,stratify=df.breached)
rf=RandomForestClassifier(n_estimators=140,max_depth=9,min_samples_leaf=3,class_weight="balanced",random_state=42,n_jobs=-1)
rf.fit(X_train2,y_train2)
pred2=rf.predict(X_test2)
prob=rf.predict_proba(X_test2)[:,1]
joblib.dump(rf,OUT/"sla_model.joblib")
pr,rc,f1,_=precision_recall_fscore_support(y_test2,pred2,average="binary",zero_division=0)
metrics={"category_accuracy":accuracy_score(y_test,pred),"category_macro_f1":report["macro avg"]["f1-score"],
         "category_report":report,"sla_accuracy":accuracy_score(y_test2,pred2),
         "sla_precision":pr,"sla_recall":rc,"sla_f1":f1,
         "sla_roc_auc":roc_auc_score(y_test2,prob)}
(OUT/"metrics.json").write_text(json.dumps(metrics,indent=2))
print(json.dumps({k:v for k,v in metrics.items() if not isinstance(v,dict)},indent=2))
print("Models saved in",OUT)
