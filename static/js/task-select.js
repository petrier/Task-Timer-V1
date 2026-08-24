(function () {
	const root = document.querySelector("[data-task-select]");
	if (!root) return;

	const heading = document.querySelector(".log-heading");
	const selectAll = root.querySelector(".task-select-all");
	const countEl = heading?.querySelector(".task-select-count");
	const deleteBtn = heading?.querySelector(".task-select-delete");
	const form = document.getElementById("task-bulk-delete");
	const scope = root.dataset.scope;
	const projectName = root.dataset.projectName || "this project";

	function rowBoxes() {
		return Array.from(root.querySelectorAll(".task-select-row"));
	}

	function selectedBoxes() {
		return rowBoxes().filter((box) => box.checked);
	}

	function sync() {
		const all = rowBoxes();
		const selected = selectedBoxes();
		const n = selected.length;
		const allSelected = n > 0 && n === all.length;

		all.forEach((box) => {
			box.closest("tr").classList.toggle("is-selected", box.checked);
		});

		if (selectAll) {
			selectAll.checked = allSelected;
			selectAll.indeterminate = n > 0 && !allSelected;
			selectAll.dataset.partial = n > 0 && !allSelected ? "1" : "";
		}

		heading?.classList.toggle("is-selecting", n > 0);

		if (countEl) {
			countEl.hidden = n === 0;
			countEl.textContent = n === 1 ? "1 selected" : `${n} selected`;
		}
		if (deleteBtn) {
			deleteBtn.hidden = n === 0;
			deleteBtn.disabled = n === 0;
			if (allSelected && scope === "log") {
				deleteBtn.textContent = "Delete all tasks";
			} else if (allSelected && scope === "project") {
				deleteBtn.textContent = "Delete all in project";
			} else {
				deleteBtn.textContent = "Delete selected";
			}
		}
	}

	selectAll?.addEventListener("change", () => {
		const checked = selectAll.dataset.partial === "1" ? false : selectAll.checked;
		rowBoxes().forEach((box) => {
			box.checked = checked;
		});
		sync();
	});

	root.addEventListener("change", (event) => {
		if (event.target.classList.contains("task-select-row")) {
			sync();
		}
	});

	form?.addEventListener("submit", (event) => {
		const selected = selectedBoxes();
		const all = rowBoxes();
		if (selected.length === 0) {
			event.preventDefault();
			return;
		}

		const allSelected = selected.length === all.length;
		let ok;

		if (allSelected && scope === "log") {
			ok =
				window.confirm(
					`This will delete every task in the Task Log (${selected.length} task${
						selected.length === 1 ? "" : "s"
					}), including all time entries. Continue?`
				) &&
				window.confirm("This cannot be undone. Delete the entire Task Log?");
		} else if (allSelected && scope === "project") {
			ok = window.confirm(
				`Delete all ${selected.length} task${
					selected.length === 1 ? "" : "s"
				} in “${projectName}”? This cannot be undone.`
			);
		} else {
			ok = window.confirm(
				`Delete ${selected.length} selected task${
					selected.length === 1 ? "" : "s"
				} and their time entries?`
			);
		}

		if (!ok) {
			event.preventDefault();
		}
	});

	sync();
})();
