// Talks to the FastAPI backend.
// Locally VITE_API_URL is empty and Vite forwards /api to http://localhost:8000.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

async function handle(response) {
  let data = null;
  try {
    data = await response.json();
  } catch {
    /* not JSON */
  }
  if (!response.ok) {
    if (!data && [500, 502, 503, 504].includes(response.status)) {
      // The dev server answers 500 with no details when the backend is not running
      throw new Error("The backend isn't responding. Make sure start-backend.bat is running, then try again.");
    }
    let message = data?.detail || `Server error (${response.status})`;
    if (Array.isArray(message)) message = message.map((d) => d.msg).join(", ");
    throw new Error(message);
  }
  return data;
}

async function request(path, options) {
  try {
    return await handle(await fetch(`${BASE}${path}`, options));
  } catch (err) {
    if (err instanceof TypeError) {
      throw new Error("Can't reach the server. Is the backend running on port 8000?");
    }
    throw err;
  }
}

export function uploadResume(file) {
  const form = new FormData();
  form.append("file", file);
  return request("/api/resume/upload", { method: "POST", body: form });
}

export function searchJobs({ profile, resumeText, query, location, remoteOnly }) {
  return request("/api/jobs/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      profile,
      resume_text: resumeText || "",
      query: query || null,
      location: location || null,
      remote_only: !!remoteOnly,
    }),
  });
}
