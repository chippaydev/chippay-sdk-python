# coding=utf-8

import requests
import json
import csv
import os
import hmac
import hashlib
import base64
from hashlib import sha256
from Crypto import Random
from Crypto.Signature import PKCS1_v1_5 as pk
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA

from rsa import key

def httpPost(url,params):
    
    headers = {}
    headers['Content-Type'] = 'application/json'
    resp = requests.post(url, data=json.dumps(params),headers=headers)
    respBody = {}
    respBody['code'] = 200
    respBody['msg'] = 'ok'
    respBody['success'] = True
    respBody['data'] = None
    if resp.status_code != 200:
        respBody['code'] = resp.status_code
        respBody['msg'] = resp.text
        return json.dumps(respBody)
    else:
        return resp.text

# POST params as JSON; a text/csv response is streamed into filePath + '.part' and verified by verifyCsvFile,
# any other response is read as a JSON error. Read timeout 660s is the longest wait without data (a CSV export ends within 600 seconds).
# returns {'status': http status, 'csv': bool, 'jsonBody': JSON error or None, 'complete': bool, 'rowCount': data rows,
#          'endCount': n of #END or None, 'message': reason when incomplete,
#          'filePath': filePath when complete, else the .part file (None when not CSV)}
def httpPostCsvToFile(url,params,filePath):

    headers = {}
    headers['Content-Type'] = 'application/json'
    result = {'status': 0, 'csv': False, 'jsonBody': None, 'complete': False,
              'rowCount': 0, 'endCount': None, 'message': None, 'filePath': None}
    with requests.post(url, data=json.dumps(params),headers=headers,timeout=(10, 660),stream=True) as resp:
        result['status'] = resp.status_code
        result['csv'] = 'text/csv' in resp.headers.get('Content-Type', '')
        if not result['csv']:
            # errors before streaming starts are small JSON
            result['jsonBody'] = resp.text
            result['message'] = 'not a CSV response'
            return result

        partFile = filePath + '.part'
        transferError = None
        with open(partFile, 'wb') as f:
            try:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            except requests.exceptions.RequestException as e:
                # the server drops the connection after #ERROR or on failure; keep what was received
                transferError = repr(e)

    try:
        result.update(verifyCsvFile(partFile))
    except (UnicodeError, csv.Error) as e:
        # truncated multi-byte char or broken CSV: report incomplete and keep the .part file
        result['complete'] = False
        result['message'] = 'invalid or incomplete CSV: ' + str(e)
    if transferError is not None:
        result['complete'] = False
        result['message'] = 'transfer broken: ' + transferError + ('' if result['message'] is None else '; ' + result['message'])
    if result['complete']:
        os.replace(partFile, filePath)
        result['filePath'] = filePath
    else:
        result['filePath'] = partFile
    return result

# reads the CSV file row by row (csv.reader, a line break inside a quoted field does not end a row);
# complete means the last row is "#END,n" and n equals the data rows
# returns {'complete': bool, 'rowCount': data rows, 'endCount': n or None, 'message': reason or None}
def verifyCsvFile(file):
    rows = 0
    lastRow = None
    with open(file, 'r', encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            if not row:
                continue #blank line
            rows += 1
            lastRow = row

    first = lastRow[0] if lastRow else ''
    if first == '#END':
        # data rows = all rows - header - #END
        dataRows = rows - 2
        endText = lastRow[1].strip() if len(lastRow) > 1 else ''
        if not endText.isdigit():
            return {'complete': False, 'rowCount': dataRows, 'endCount': None, 'message': 'invalid #END line: ' + ','.join(lastRow)}
        endCount = int(endText)
        complete = endCount == dataRows
        return {'complete': complete, 'rowCount': dataRows, 'endCount': endCount,
                'message': None if complete else '#END count %d does not match data rows %d' % (endCount, dataRows)}
    # data rows = all rows - header - (#ERROR line if any)
    isError = first.startswith('#ERROR')
    return {'complete': False, 'rowCount': max(0, rows - 1 - (1 if isError else 0)), 'endCount': None,
            'message': ','.join(lastRow) if isError else 'no #END (export timed out after 600 seconds or connection closed)'}

def removeEmptyValue(params):
    for k in list(params.keys()):
        if params[k] == None or str(params[k]) == '':
            del params[k]

def getBaseString(params):

    removeEmptyValue(params)

    keys = sorted(params)
    size = len(params)
    i = 0;
    baseString = ''
    for key in keys:
        i=i+1;
        if i == size:
            baseString=baseString+key+"="+str(params[key])
        else:
            baseString=baseString+key+"="+str(params[key])+"&"
    return baseString

def md5(data):
    m = hashlib.md5()
    m.update(data.encode('utf-8'))
    return m.hexdigest()

def hmacSha256(data,secretKey):
   return hmac.new(secretKey.encode('utf-8'), data.encode('utf-8'), digestmod=sha256).hexdigest()


def rsaSign(data,privateKey):
    pkcs8Key = RSA.import_key(base64.b64decode(privateKey))
    h = SHA256.new(data.encode('utf-8'))
    signer = pk.new(pkcs8Key)
    signature = signer.sign(h)
    return base64.b64encode(signature).decode()


def rsaVerify(data, publicKey, sign):
    try:
        pkcs8Key = RSA.import_key(base64.b64decode(publicKey))
        h = SHA256.new(data.encode('utf-8'))
        signer = pk.new(pkcs8Key)
        decoded_sign = base64.b64decode(sign)
        return signer.verify(h, decoded_sign)
    except Exception as e:
        print(f"[verify error] {e}")
        return False

def genKey():

    seeds = Random.new().read
    rsa = RSA.generate(1024, seeds)
    privateKey =base64.b64encode(rsa.exportKey(format='DER')).decode()
    publicKey = base64.b64encode(rsa.publickey().exportKey(format='DER')).decode()

    keys = {}
    keys['pubKey'] = publicKey
    keys['privKey'] = privateKey
    return keys

if __name__ == '__main__':

    params = {}
    params['d'] = 20
    params['c'] = '111'
    params['a'] = '2222'
    params['m'] = 100
    params['n'] = '1'
    params['l'] = None
    baseString = getBaseString(params)
    print(baseString)
    print(md5(baseString))
    print(hmacSha256(baseString,'xxxxxxxxxxxxxxxx'))

    keys = genKey()
    privKey = keys['privKey']
    pubKey = keys['pubKey']

    print(privKey)
    print(pubKey)

    sign = rsaSign(baseString,privKey)
    corrupted_bytes = bytearray(base64.b64decode(sign))
    corrupted_bytes[5] ^= 0xFF
    broken_sign = base64.b64encode(corrupted_bytes).decode()
    print(sign)

    print("Signature verify (correct):", rsaVerify(baseString, pubKey, sign))
    print("Signature verify (wrong content):", rsaVerify(baseString + "extra", pubKey, sign))
    print("Signature verify (wrong sign):", rsaVerify(baseString, pubKey, broken_sign))
