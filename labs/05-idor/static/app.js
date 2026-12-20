// A12 経費精算 のフロントエンド

// 自分の申請一覧を API から取得して表に描く
async function loadExpenses() {
  const table = document.querySelector("#expense-table tbody");
  if (!table) return;
  const userId = document.querySelector("#me").dataset.userId;
  const res = await fetch(`/api/expenses?user_id=${userId}`);
  const data = await res.json();
  table.replaceChildren();
  if (data.expenses.length === 0) {
    const tr = table.insertRow();
    const td = tr.insertCell();
    td.colSpan = 4;
    td.textContent = "申請はまだありません。";
    return;
  }
  for (const e of data.expenses) {
    const tr = table.insertRow();
    const link = document.createElement("a");
    link.href = `/expenses/${e.id}`;
    link.textContent = `#${e.id}`;
    tr.insertCell().append(link);
    tr.insertCell().textContent = e.title;
    const amount = tr.insertCell();
    amount.className = "num";
    amount.textContent = `${e.amount.toLocaleString()} 円`;
    tr.insertCell().textContent = e.status;
  }
}

// 承認(上長の画面にだけボタンが表示される)
async function approve(expenseId) {
  const res = await fetch(`/api/expenses/${expenseId}/approve`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error);
    return;
  }
  location.reload();
}

document.querySelectorAll(".approve-button").forEach((button) => {
  button.addEventListener("click", () => approve(button.dataset.expenseId));
});
loadExpenses();
