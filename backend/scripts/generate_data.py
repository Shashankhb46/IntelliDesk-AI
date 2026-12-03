from pathlib import Path
import random, pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"; OUT.mkdir(exist_ok=True)
random.seed(42)

examples={
"Technical Support":["the application crashes when I open the dashboard","the website is very slow and pages keep loading","I cannot upload my document because the system shows an error","the service is unavailable after the latest update","my device is not connecting to the company network"],
"Payment & Billing":["my card was charged twice for one order","payment deducted but the transaction shows failed","the invoice has an incorrect amount","I cannot complete checkout because payment fails","I was charged but did not receive a payment confirmation"],
"Account & Login":["I forgot my password and reset link is not arriving","my account is locked and I cannot sign in","two factor authentication code is not working","I cannot update my account profile","login page says invalid credentials even with correct password"],
"Delivery & Shipping":["my package has not arrived on the promised date","tracking status has not changed for five days","the delivery address was entered incorrectly","I received only part of my shipment","courier says delivered but I did not receive it"],
"Product & Service":["the product feature is not working as described","I received a damaged item and need assistance","the service quality is below the promised standard","the product specification on the page is incorrect","the application feature is missing from my subscription"],
"Refund & Cancellation":["please cancel my order and process a refund","my refund has not arrived after ten business days","I want to return the item and get my money back","cancellation request is still pending","refund status has not been updated"],
"Security & Fraud":["I noticed suspicious access to my account","someone changed my account details without permission","I received an alert about an unknown login","I believe there is a security breach affecting our users","there are unauthorized transactions on my account"],
"General Enquiry":["please explain the available subscription plans","I need information about your business hours","where can I find the product user guide","I would like to know your return policy","please help me understand the service options"]
}
rows=[]
for category, texts in examples.items():
    for i in range(450):
        text=random.choice(texts)
        prefix=random.choice(["Hello support, ","Please help: ","I need assistance because ",""])
        suffix=random.choice([""," This is affecting my work."," Please advise what I should do."," I have already tried again."])
        impact=random.randint(1,5)
        sev="Critical" if category=="Security & Fraud" and random.random()<.35 else "High" if impact>=4 else "Medium" if impact>=2 else "Low"
        workload=random.randint(0,35)
        remaining=random.randint(10,2500)
        p=min(.94,.06+({"Low":0,"Medium":.10,"High":.20,"Critical":.30}[sev])+workload*.012+(0.22 if remaining<60 else 0))
        breached=int(random.random()<p)
        rows.append({"text":prefix+text+suffix,"category":category,"severity":sev,
                     "impact":impact,"workload":workload,"remaining_minutes":remaining,"breached":breached})
df=pd.DataFrame(rows).sample(frac=1,random_state=42)
df.to_csv(OUT/"synthetic_complaints.csv",index=False)
print(f"Created {len(df)} synthetic complaint records at {OUT/'synthetic_complaints.csv'}")
