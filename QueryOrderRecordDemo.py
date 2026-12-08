# coding=utf-8

import json
import math
import time
from ApiV2 import ApiV2

URL = 'https://open-v2.chippaytest.com/cola/apiOpen/merchant/queryOrderRecord'
COMPANY_ID = '12511234561' #merchantId
PRIVATE_KEY = 'YOUR_PRIVATE_KEY' #PKCS8 base64, the public key must be uploaded as "reconciliation query" type
RATE_LIMIT_SECONDS = 60 #one query per merchant every 60 seconds


def buildParams(outputType, page=None, pageSize=None):
    params = {}
    params['companyId'] = COMPANY_ID
    params['recordType'] = 1; #1 express order, 2 merchant P2P order, 3 deposit order, 4 asset flow
    params['orderType'] = 1; #recordType 1/2 required, 1 buy, 2 sell
    params['startTime'] = '2026-10-01 00:00:00'; #UTC+8, inclusive
    params['endTime'] = '2026-10-31 00:00:00'; #UTC+8, exclusive, range 10 minutes to 31 days
    params['outputType'] = outputType #JSON or CSV
    if page is not None: #JSON only, CSV ignores page/pageSize
        params['page'] = page
        params['pageSize'] = pageSize #1-500
    return params


# JSON: paged, wait 60 seconds between pages
def queryJson(pageSize=500):
    apiV2 = ApiV2(PRIVATE_KEY)
    page = 1
    while True:
        resp = json.loads(apiV2.call(URL, buildParams('JSON', page, pageSize)))
        if resp['code'] != 200:
            print('error', resp['code'], resp['msg'])
            return
        data = resp['data']
        print('page', page, 'records', len(data['records']), 'totalCount', data['totalCount'])
        if page >= math.ceil(data['totalCount'] / pageSize):
            return
        page += 1
        time.sleep(RATE_LIMIT_SECONDS)


# CSV: one request streams all records (no paging) into a file; callCsvToFile checks #END against the data rows
def queryCsv():
    params = buildParams('CSV')
    filePath = 'order_record_%s_%s_%s.csv' % (params['recordType'],
                                              params['startTime'][:10].replace('-', ''),
                                              params['endTime'][:10].replace('-', ''))
    result = ApiV2(PRIVATE_KEY).callCsvToFile(URL, params, filePath)
    if not result['csv']:
        # errors before streaming starts (params, sign, rate limit 8053, busy 6060...) are returned as JSON
        print('error', result['status'], result['jsonBody'])
        return False
    if result['complete']:
        print('complete, saved', result['filePath'], 'count', result['rowCount'])
        return True
    # #ERROR, no #END (timeout or connection closed) or count mismatch: discard and query again
    print('incomplete:', result['message'], ', partial file', result['filePath'])
    return False


if __name__ == '__main__':
    queryJson()
    time.sleep(RATE_LIMIT_SECONDS)
    queryCsv()
