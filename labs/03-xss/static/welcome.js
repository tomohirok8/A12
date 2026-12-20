// 発展: DOM ベース XSS
// URL の # 以降(location.hash)を、そのまま innerHTML に入れているため脆弱です。
// # 以降はサーバーに送られないので、サーバー側のログや対策では気づけません。
//
// 修正するなら: innerHTML ではなく textContent を使います。
//   document.getElementById("greeting").textContent = "ようこそ、" + name + " さん";
const name = decodeURIComponent(location.hash.slice(1)) || "ゲスト";
document.getElementById("greeting").innerHTML = "ようこそ、" + name + " さん";
