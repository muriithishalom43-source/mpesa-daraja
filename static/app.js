const form = document.getElementById("paymentForm");
const statusBox = document.getElementById("status");
const logsBox = document.getElementById("logsBox");
const checkLogsBtn = document.getElementById("checkLogsBtn");

function showStatus(message, type = "success") {
  statusBox.classList.remove("hidden", "success", "error");
  statusBox.classList.add(type);
  statusBox.textContent = message;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const payload = {
    phone: document.getElementById("phone").value.trim(),
    amount: document.getElementById("amount").value.trim(),
    account_reference: document.getElementById("account_reference").value.trim(),
    transaction_desc: document.getElementById("transaction_desc").value.trim(),
  };

  showStatus("Sending STK Push request...", "success");

  try {
    const res = await fetch("/stkpush", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    if (!res.ok || !data.success) {
      throw new Error(JSON.stringify(data, null, 2));
    }

    showStatus(
      "STK push sent successfully.\n\nResponse:\n" +
      JSON.stringify(data.data, null, 2),
      "success"
    );
  } catch (err) {
    showStatus("Request failed.\n\n" + err.message, "error");
  }
});

checkLogsBtn.addEventListener("click", async () => {
  try {
    const res = await fetch("/logs");
    const data = await res.json();
    logsBox.classList.remove("hidden");
    logsBox.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    showStatus("Could not load logs.", "error");
  }
});