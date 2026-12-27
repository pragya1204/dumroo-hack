// Talks to the Python network.

export async function read(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`The network replied ${response.status}`);
  return response.json();
}

// Everything a human can press needs the human password.
export async function send(path, body, password) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Human-Password": password },
    body: JSON.stringify(body),
  });
  const reply = await response.json();
  if (response.ok) return reply;
  const error = new Error(typeof reply.detail === "string" ? reply.detail : "The network couldn't read that request");
  error.status = response.status;
  throw error;
}
