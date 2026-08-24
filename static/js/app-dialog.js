(function () {
	const dialog = document.getElementById("app-dialog");
	if (!dialog) return;

	const titleEl = document.getElementById("app-dialog-title");
	const bodyEl = document.getElementById("app-dialog-body");
	const cancelBtn = document.getElementById("app-dialog-cancel");
	const confirmBtn = document.getElementById("app-dialog-confirm");

	function openDialog({ title, body, confirmLabel, cancelLabel, showCancel }) {
		return new Promise((resolve) => {
			titleEl.textContent = title;
			bodyEl.textContent = body;
			confirmBtn.textContent = confirmLabel;
			confirmBtn.value = "confirm";
			cancelBtn.textContent = cancelLabel;
			cancelBtn.hidden = !showCancel;

			const onClose = () => {
				dialog.removeEventListener("close", onClose);
				resolve(dialog.returnValue === "confirm");
			};
			dialog.addEventListener("close", onClose);
			dialog.showModal();
		});
	}

	window.appConfirm = function (options) {
		return openDialog({
			title: options.title,
			body: options.body,
			confirmLabel: options.confirmLabel || "OK",
			cancelLabel: options.cancelLabel || "Cancel",
			showCancel: true,
		});
	};

	window.appAlert = function (options) {
		return openDialog({
			title: options.title || "Task Timer",
			body: options.body,
			confirmLabel: options.confirmLabel || "OK",
			cancelLabel: "Cancel",
			showCancel: false,
		});
	};

	document.addEventListener("submit", (event) => {
		const form = event.target;
		if (!(form instanceof HTMLFormElement) || !form.dataset.confirm) return;
		event.preventDefault();
		window
			.appConfirm({
				title: form.dataset.confirmTitle || "Please confirm",
				body: form.dataset.confirm,
				confirmLabel: form.dataset.confirmLabel || "Delete",
			})
			.then((ok) => {
				if (ok) form.submit();
			});
	});
})();
