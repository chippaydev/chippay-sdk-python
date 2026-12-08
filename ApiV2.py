# coding=utf-8

from utils import getBaseString, hmacSha256, httpPost, httpPostCsvToFile, md5, rsaSign


class ApiV2:
    def __init__(self,privateKey):
        self.privateKey = privateKey
    
    def call(self,url,params):
        baseString = getBaseString(params)
        sign = rsaSign(baseString,self.privateKey)
        params['sign'] = sign
        return httpPost(url,params)

    # for CSV export (e.g. queryOrderRecord outputType=CSV): signs and posts like call,
    # streams the CSV into filePath + '.part' without holding it in memory, then checks "#END,n" against the data rows;
    # renamed to filePath only when complete. A JSON error is returned in jsonBody and no file is created.
    # A broken transfer does not raise, it returns complete=False. See httpPostCsvToFile for the returned dict
    # filePath: full path of the CSV file, including the file name
    def callCsvToFile(self,url,params,filePath):
        params = dict(params) #do not modify the caller's dict
        baseString = getBaseString(params)
        sign = rsaSign(baseString,self.privateKey)
        params['sign'] = sign
        return httpPostCsvToFile(url,params,filePath)
