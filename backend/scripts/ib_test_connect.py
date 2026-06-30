from ib_insync import *

ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

print("Connected:", ib.isConnected())
accounts = ib.managedAccounts()
print(accounts)


account_summary = ib.accountSummary()
for item in account_summary:
	print(item.tag, item.value)

# جلب بيانات السوق لسهم AAPL
contract = Stock('AAPL', 'SMART', 'USD')
market_data = ib.reqMktData(contract)
ib.sleep(2)
print(market_data.last, market_data.bid, market_data.ask)
