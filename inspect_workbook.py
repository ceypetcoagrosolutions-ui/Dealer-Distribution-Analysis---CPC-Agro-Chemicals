import openpyxl
w=openpyxl.load_workbook('CPC_Agro_Dealer_Analysis_Workbook (1).xlsx', data_only=False)
print(w.sheetnames)
for s in w:
 print('SHEET',s.title,s.max_row,s.max_column)
 for r in s.iter_rows(min_row=1,max_row=min(s.max_row,12),values_only=True): print(r)
