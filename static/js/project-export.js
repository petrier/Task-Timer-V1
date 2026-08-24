(function () {
	const dialog = document.getElementById("export-dialog");
	const form = dialog?.querySelector(".export-dialog-form");
	const projectInput = document.getElementById("export-project-id");
	const projectLabel = document.getElementById("export-project-label");
	const segmentsInput = document.getElementById("export-segments");
	const cancelBtn = document.getElementById("export-cancel");
	if (!dialog || !form || !projectInput) return;

	document.querySelectorAll(".export-open").forEach((button) => {
		button.addEventListener("click", () => {
			projectInput.value = button.dataset.projectId || "";
			projectLabel.textContent = button.dataset.projectName || "this project";
			if (segmentsInput) segmentsInput.checked = false;
			dialog.showModal();
		});
	});

	cancelBtn?.addEventListener("click", () => dialog.close());

	form.addEventListener("submit", () => {
		dialog.close();
	});
})();
