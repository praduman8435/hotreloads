const API_BASE = "/api";

const form = document.getElementById("job-form");
const input = document.getElementById("job-input");
const formStatus = document.getElementById("form-status");
const jobsBody = document.getElementById("jobs-body");

async function submitJob(text) {
  const res = await fetch(`${API_BASE}/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ input: text }),
  });
  if (!res.ok) {
    throw new Error(`submit failed: ${res.status}`);
  }
  return res.json();
}

async function fetchJobDetail(jobId) {
  const res = await fetch(`${API_BASE}/jobs/${jobId}`);
  if (!res.ok) return null;
  return res.json();
}

async function refreshJobs() {
  const res = await fetch(`${API_BASE}/jobs`);
  if (!res.ok) return;
  const jobs = await res.json();

  const rows = await Promise.all(
    jobs.map(async (job) => {
      const detail = await fetchJobDetail(job.id);
      const result = detail && detail.result ? detail.result : "-";
      return `<tr>
        <td>${job.id}</td>
        <td>${job.status}</td>
        <td>${new Date(job.updated_at).toLocaleTimeString()}</td>
        <td>${result}</td>
      </tr>`;
    })
  );
  jobsBody.innerHTML = rows.join("");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formStatus.textContent = "Submitting...";
  try {
    const { job_id } = await submitJob(input.value);
    formStatus.textContent = `Submitted. Job ID: ${job_id}`;
    input.value = "";
    refreshJobs();
  } catch (err) {
    formStatus.textContent = `Error: ${err.message}`;
  }
});

refreshJobs();
setInterval(refreshJobs, 2000);
