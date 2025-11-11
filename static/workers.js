document.addEventListener("DOMContentLoaded", () => {
  const addBtn = document.getElementById("add-worker");
  const tableBody = document.querySelector("#workers-table tbody");
  const hiddenInput = document.getElementById("workers_json");
  const form = document.getElementById("upload-form");

  let nextId = 1;

  function addWorkerRow(id = nextId, grade = 4, equipment = "") {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><input type="number" value="${id}" class="id"></td>
      <td><input type="number" value="${grade}" class="grade" min="1" max="6"></td>
      <td><input type="text" value="${equipment}" class="equipment"></td>
      <td><button type="button" class="remove">✖</button></td>
    `;
    row.querySelector(".remove").onclick = () => row.remove();
    tableBody.appendChild(row);
    nextId++;
  }

  addBtn.addEventListener("click", () => addWorkerRow());

  form.addEventListener("submit", () => {
    const rows = tableBody.querySelectorAll("tr");
    const workers = Array.from(rows).map(r => ({
      id: parseInt(r.querySelector(".id").value || "0"),
      grade: parseInt(r.querySelector(".grade").value || "0"),
      equipment: r.querySelector(".equipment").value.trim()
    })).filter(w => w.id && w.equipment);
    hiddenInput.value = JSON.stringify(workers);
  });
});