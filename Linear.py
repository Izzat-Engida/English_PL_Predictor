import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix,accuracy_score
from sklearn.linear_model import LinearRegression,LogisticRegression
from sklearn.tree import  DecisionTreeClassifier,DecisionTreeRegressor
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC,SVR
from sklearn.preprocessing import StandardScaler


# file=pd.read_csv('spam.csv',encoding='iso-8859-1')
# file=file.rename(columns={'v1':'type','v2':'mess'})
# file['type']=file['type'].map({'spam':1,'ham':0})
# x=file['mess']
# y=file['type']
# vector=TfidfVectorizer()
# x=vector.fit_transform(x)
#
# x_train,x_test,y_train,y_test=train_test_split(x,y,test_size=0.2,random_state=42)
# model=MultinomialNB()
# model.fit(x_train,y_train)
# pred=model.predict(x_test)
# cm=confusion_matrix(y_test,pred)
# print(cm)
#

