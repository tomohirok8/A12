# minijwt 変更履歴

## 1.0.0(セキュリティ修正・互換性のない変更あり)
- **セキュリティ修正(A12-ADV-2026-0012)**: 署名なし(`alg: none`)のトークンを、検証せずに受け付けてしまう不具合を修正。
  `alg: none` はどんな場合も拒否するようにした
- **互換性のない変更**: `decode()` の引数 `algorithms` を**必須**にした。アプリで使うアルゴリズムを必ず指定すること。
  ```python
  # 0.9.x
  claims = minijwt.decode(token, SECRET)
  # 1.0.0 以降
  claims = minijwt.decode(token, SECRET, algorithms=["HS256"])
  ```
  指定しないと `TypeError: decode() missing 1 required keyword-only argument: 'algorithms'` になる
- トークンのヘッダーに書かれたアルゴリズムは、`algorithms` に含まれるときだけ使うようにした

## 0.9.1
- 有効期限(`exp`)の確認で、数値以外が入っていたときにエラーになる不具合を修正

## 0.9.0
- HS384 / HS512 に対応
- `decode()` に、使うアルゴリズムを指定する引数 `algorithms` を追加(省略可)

## 0.8.0
- 最初のリリース
