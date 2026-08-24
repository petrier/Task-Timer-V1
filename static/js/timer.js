let projects = [];
const initialProjectsEl = document.getElementById("initial-projects");
if (initialProjectsEl) {
	projects = JSON.parse(initialProjectsEl.textContent);
}
let activeRow = null;
const taskRows = [];

const SYNC_KEY = "task-timer-sync";
const syncChannel =
	typeof BroadcastChannel !== "undefined"
		? new BroadcastChannel("task-timer-sync")
		: null;

let syncTimeout = null;
let isSyncing = false;

function broadcastSync() {
	if (syncChannel) {
		syncChannel.postMessage({ type: "sync" });
	}
	try {
		localStorage.setItem(SYNC_KEY, String(Date.now()));
	} catch (_) {}
}

function scheduleSync() {
	if (syncTimeout) clearTimeout(syncTimeout);
	syncTimeout = setTimeout(() => {
		syncTimeout = null;
		syncFromServer();
	}, 100);
}

class TaskTimerRow {
	constructor(element) {
		this.el = element;
		this.projectSelect = element.querySelector(".project-select");
		this.taskNameInput = element.querySelector(".task-name");
		this.startBtn = element.querySelector(".start-btn");
		this.stopBtn = element.querySelector(".stop-btn");
		this.endBtn = element.querySelector(".end-btn");
		this.display = element.querySelector(".timer-display");
		this.removeBtn = element.querySelector(".remove-btn");
		this.newProjectForm = element.querySelector(".new-project-form");
		this.newProjectName = element.querySelector(".new-project-name");
		this.createProjectBtn = element.querySelector(".create-project-btn");
		this.cancelProjectBtn = element.querySelector(".cancel-project-btn");

		this.taskId = null;
		this.startTime = null;
		this.elapsed = 0;
		this.intervalId = null;
		this.isRunning = false;

		this.bindEvents();
	}

	bindEvents() {
		this.startBtn.addEventListener("click", () => this.start());
		this.stopBtn.addEventListener("click", () => this.stop());
		this.endBtn.addEventListener("click", () => this.end());
		this.removeBtn.addEventListener("click", () => this.remove());
		this.projectSelect.addEventListener("change", () =>
			this.onProjectChange(),
		);
		this.createProjectBtn.addEventListener("click", () =>
			this.createProject(),
		);
		this.cancelProjectBtn.addEventListener("click", () =>
			this.hideNewProjectForm(),
		);
		this.taskNameInput.addEventListener("keydown", (e) => {
			if (e.key === "Enter") {
				e.preventDefault();
				if (!this.isRunning) this.start();
			}
		});
		this.newProjectName.addEventListener("keydown", (e) => {
			if (e.key === "Enter") {
				e.preventDefault();
				this.createProject();
			}
		});
	}

	onProjectChange() {
		if (this.projectSelect.value === "__new__") {
			this.newProjectForm.classList.remove("hidden");
			this.newProjectName.focus();
		} else {
			this.hideNewProjectForm();
		}
	}

	hideNewProjectForm() {
		this.newProjectForm.classList.add("hidden");
		this.newProjectName.value = "";
		if (this.projectSelect.value === "__new__") {
			this.projectSelect.value = "";
		}
	}

	async createProject() {
		const name = this.newProjectName.value.trim();
		if (!name) {
			await window.appAlert({ body: "Please enter a project name." });
			return;
		}

		const response = await fetch("/api/projects", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ name }),
		});

		if (!response.ok) {
			const err = await response.json();
			await window.appAlert({
				body: err.error || "Could not create project",
			});
			return;
		}

		const project = await response.json();
		addProjectToAllSelects(project);
		this.projectSelect.value = String(project.id);
		this.hideNewProjectForm();
		broadcastSync();
	}

	updateDisplay() {
		const diff = Date.now() - this.startTime + this.elapsed;
		const date = new Date(diff);
		this.display.textContent = date.toISOString().substr(11, 8);
	}

	displayElapsed() {
		const date = new Date(this.elapsed);
		this.display.textContent = date.toISOString().substr(11, 8);
	}

	applyServerState(data) {
		this.projectSelect.value = String(data.project_id);
		this.taskNameInput.value = data.name;
		this.taskId = data.id;
		this.elapsed = (data.elapsed_seconds || 0) * 1000;

		if (data.running_since) {
			if (this.intervalId) clearInterval(this.intervalId);
			this.startTime = new Date(data.running_since).getTime();
			this.updateDisplay();
			this.intervalId = setInterval(() => this.updateDisplay(), 1000);
			this.setRunningState(true);
			activeRow = this;
		} else {
			if (this.intervalId) clearInterval(this.intervalId);
			this.intervalId = null;
			this.startTime = null;
			this.displayElapsed();
			this.setRunningState(false);
			this.endBtn.disabled = false;
			if (activeRow === this) activeRow = null;
		}
	}

	setRunningState(running) {
		this.isRunning = running;
		this.el.classList.toggle("task-row--running", running);
		this.startBtn.disabled = running;
		this.stopBtn.disabled = !running;
		this.endBtn.disabled = running;
		this.projectSelect.disabled = running;
		this.taskNameInput.disabled = running;
		this.removeBtn.disabled = running;
	}

	async start() {
		const projectId = this.projectSelect.value;
		const taskName = this.taskNameInput.value.trim();

		if (!projectId || projectId === "__new__") {
			await window.appAlert({ body: "Please select a project." });
			return;
		}
		if (!taskName) {
			await window.appAlert({ body: "Please enter a task name." });
			return;
		}

		if (activeRow && activeRow !== this) {
			await activeRow.stop();
		}

		const response = await fetch("/start_task", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({
				project_id: Number(projectId),
				task_name: taskName,
			}),
		});

		if (!response.ok) {
			const err = await response.json();
			await window.appAlert({
				body: err.error || "Could not start task",
			});
			return;
		}

		const data = await response.json();
		this.taskId = data.task_id;
		this.startTime = new Date(data.running_since).getTime();
		this.intervalId = setInterval(() => this.updateDisplay(), 1000);
		this.setRunningState(true);
		activeRow = this;
		broadcastSync();
	}

	async stop() {
		if (!this.isRunning) return;

		clearInterval(this.intervalId);
		this.elapsed += Date.now() - this.startTime;
		this.intervalId = null;

		const response = await fetch("/stop_timer", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({
				task_id: this.taskId,
				start_time: new Date(this.startTime).toISOString(),
			}),
		});

		if (!response.ok) {
			await window.appAlert({ body: "Could not save time segment." });
			return;
		}

		this.setRunningState(false);
		this.endBtn.disabled = false;
		if (activeRow === this) activeRow = null;
		broadcastSync();
	}

	async end() {
		if (this.isRunning) {
			await this.stop();
		}

		if (!this.taskId) return;

		const response = await fetch("/end_task", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ task_id: this.taskId }),
		});

		if (!response.ok) {
			await window.appAlert({ body: "Could not end task." });
			return;
		}

		this.reset();
		broadcastSync();
	}

	reset() {
		clearInterval(this.intervalId);
		this.intervalId = null;
		this.taskId = null;
		this.startTime = null;
		this.elapsed = 0;
		this.display.textContent = "00:00:00";
		this.setRunningState(false);
		this.endBtn.disabled = true;
		this.projectSelect.disabled = false;
		this.taskNameInput.disabled = false;
		this.removeBtn.disabled = false;
		if (activeRow === this) activeRow = null;
	}

	async remove() {
		if (this.isRunning) {
			await window.appAlert({
				title: "Timer is running",
				body: "Stop the timer before removing this row.",
			});
			return;
		}
		if (this.taskId) {
			const ok = await window.appConfirm({
				title: "Remove open task?",
				body: "This task is still open. Remove the row anyway?",
				confirmLabel: "Remove",
			});
			if (!ok) return;
		}
		this.el.remove();
		const idx = taskRows.indexOf(this);
		if (idx >= 0) taskRows.splice(idx, 1);
		if (activeRow === this) activeRow = null;
	}
}

function addProjectToAllSelects(project) {
	projects.push(project);
	document.querySelectorAll(".project-select").forEach((select) => {
		const newOption = document.createElement("option");
		newOption.value = String(project.id);
		newOption.textContent = project.name;
		const newProjectOption = select.querySelector('option[value="__new__"]');
		select.insertBefore(newOption, newProjectOption);
	});
}

function populateProjectSelect(select) {
	const current = select.value;
	select.innerHTML = "";
	const placeholder = document.createElement("option");
	placeholder.value = "";
	placeholder.textContent = "Select project…";
	select.appendChild(placeholder);

	projects.forEach((project) => {
		const option = document.createElement("option");
		option.value = String(project.id);
		option.textContent = project.name;
		select.appendChild(option);
	});

	const newOption = document.createElement("option");
	newOption.value = "__new__";
	newOption.textContent = "+ New project…";
	select.appendChild(newOption);

	if (current) select.value = current;
}

function addTaskRow() {
	const template = document.getElementById("task-row-template");
	const clone = template.content.cloneNode(true);
	document.getElementById("task-list").appendChild(clone);
	const rowEl = document.getElementById("task-list").lastElementChild;
	populateProjectSelect(rowEl.querySelector(".project-select"));
	const row = new TaskTimerRow(rowEl);
	taskRows.push(row);
	return row;
}

async function syncFromServer() {
	if (isSyncing) return;
	isSyncing = true;
	try {
		const [tasksRes, projectsRes] = await Promise.all([
			fetch("/api/open_tasks"),
			fetch("/api/projects"),
		]);

		if (projectsRes.ok) {
			projects = await projectsRes.json();
			document
				.querySelectorAll(".project-select")
				.forEach(populateProjectSelect);
		}

		const tasks = tasksRes.ok ? await tasksRes.json() : [];
		const taskMap = new Map(tasks.map((task) => [task.id, task]));
		const toRemove = [];

		for (const row of taskRows) {
			if (!row.taskId) continue;
			const serverTask = taskMap.get(row.taskId);
			if (!serverTask) {
				toRemove.push(row);
			} else {
				row.applyServerState(serverTask);
				taskMap.delete(row.taskId);
			}
		}

		for (const row of toRemove) {
			row.el.remove();
			const idx = taskRows.indexOf(row);
			if (idx >= 0) taskRows.splice(idx, 1);
			if (activeRow === row) activeRow = null;
		}

		for (const task of taskMap.values()) {
			const row = addTaskRow();
			row.applyServerState(task);
		}

		if (taskRows.length === 0) {
			addTaskRow();
		}
	} finally {
		isSyncing = false;
	}
}

document.addEventListener("DOMContentLoaded", () => {
	document
		.getElementById("add-task-btn")
		.addEventListener("click", () => addTaskRow());
	syncFromServer();

	if (syncChannel) {
		syncChannel.onmessage = () => scheduleSync();
	}
	window.addEventListener("storage", (e) => {
		if (e.key === SYNC_KEY) scheduleSync();
	});
	document.addEventListener("visibilitychange", () => {
		if (document.visibilityState === "visible") scheduleSync();
	});
});
