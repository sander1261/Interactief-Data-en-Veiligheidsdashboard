


import glob
import os

import numpy as np
import pandas as pd

from lists import income_cols, income_keywords

path = "./data/income_data/"

csv_files = glob.glob(os.path.join(path, "*.csv"))

cols_dict = {}

for f in csv_files:
    
    df = pd.read_csv(f)
    
    # print the location and filename
    #print('Location:', f)
    #print('File Name:', f.split("\\")[-1])
    
    # print the content
    #print('Content:')
    #print(df)
    '''
    for col in income_cols:
        if col in df:
            print(f"{col} in {f}\n")
        else:
            print(f"{col} not in {f}\n")
    '''
    #for keyword in income_keywords:

    cols = [col for col in df.columns if "Inkomen" in col]
    cols_dict.update({f"{f}": cols})
        

print("Script finished!")