# chippay-sdk-python

dependency python3 requests pycryptodome

```
pip install requests pycryptodome rsa
```

私钥格式：PKCS8 base64（不含 `-----BEGIN PRIVATE KEY-----` 头尾）。

## 订单记录查询（queryOrderRecord）

`POST {domain}/cola/apiOpen/merchant/queryOrderRecord`，按时间区间查询商户的订单或流水记录，可输出 JSON（分页）或 CSV（一次导出全部）。完整参数与字段见 API 文档。

- 签名使用「对账查询」私钥：对应公钥需在商户后台以「对账查询」类型上传并启用，与下单使用的私钥分开；未设置或用错私钥返回 `6015`。
- 限流：同一商户 60 秒内只能查询一次（JSON、CSV 共用），上一次查询尚未结束时再查也会返回 `8053`；验签失败或参数错误不计入，其他请求（含返回 `6060`、`8053` 的请求）都计入；JSON 翻页时每页之间需间隔 60 秒。
- 时间：`startTime`（含）、`endTime`（不含），UTC+8，格式 `yyyy-MM-dd HH:mm:ss`，区间 10 分钟～31 天。
- JSON：分页，`page` 默认 1、`pageSize` 默认 100、最大 500；总笔数在 `data.totalCount`。
- CSV：一次以串流方式导出区间内全部数据，**不分页**（`page`、`pageSize` 会被忽略）。内容为 UTF-8（含 BOM）、CRLF 换行，可直接存档。
  - 成功：最后一行为 `#END,<数据笔数>`。
  - 中途查询失败：最后一行为 `#ERROR,查询失败 Query failed`，随后连接中断。
  - 单次导出最长 600 秒，超时会提前结束，**没有 `#END`**。
  - 请一律以最后一行是否为 `#END`（且笔数相符）判断数据是否完整，否则请重新查询或缩小时间区间。
  - 同时导出的请求过多时返回 `6060`（系统繁忙），该次请求已计入 60 秒限流，请 60 秒后重试。
  - HTTP 客户端的读取超时请设为 600 秒以上，避免大数据量时被客户端提前断开。
- 出错时（包括请求 CSV、但在开始传输前就失败）返回 JSON 错误（如 `{"code":8053,...}`），HTTP 状态为 200；可用 `Content-Type` 判断：`text/csv` 为数据，其余为错误（`callCsvToFile` 已处理）。

### callCsvToFile（CSV 导出）

与 `call` 相同方式签名、POST，CSV **边接收边写入文件**，不整份读进内存，适合大数据量；JSON 查询请继续使用 `call`。

- `filePath`：CSV 文件完整路径（含文件名），由调用方决定。下载中写入 `filePath + ".part"`。
- 下载完成后 SDK 自动核对：以 CSV 解析（引号内换行不算新行）计算数据行数，与最后一行 `#END,n` 比对；相符才改名为 `filePath`，`complete` 为 true。
- `#ERROR`、没有 `#END`（超时或连接中断）、笔数不符：`complete` 为 false，`message` 为原因，已收到的内容保留在 `.part` 供排查；**请整份作废并重新查询**。
- 传输中断（如服务端写出 `#ERROR` 后断开连接）不会抛错，结果为 `complete=false`。
- 开始传输前就失败（参数、验签、`8053`、`6060`…）时不建立文件，`csv` 为 false，JSON 错误在 `jsonBody`。
- 返回字段：`status`（HTTP 状态）、`csv`、`jsonBody`、`complete`、`rowCount`（数据行数，不含表头与最后一行）、`endCount`（`#END` 的笔数，没有为空）、`message`、`filePath`（完整时为正式文件，否则为 `.part`）。
- 读取超时 660 秒（多久没有收到数据）；连不上服务器时与 `call` 一样抛出 requests 异常。不会修改传入的 `params`。

```python
from ApiV2 import ApiV2

r = ApiV2(privateKey).callCsvToFile(url, params, '/data/order_record_1_20261001_20261031.csv')
if not r['csv']:
    pass  # JSON 错误：r['jsonBody']
elif r['complete']:
    pass  # 完整：r['filePath']，共 r['rowCount'] 笔
else:
    pass  # 不完整：r['message']，请重新查询
```

示例：`QueryOrderRecordDemo.py`（JSON 翻页、CSV 导出到文件、错误判断）。
