function unreachable() {
  const error = new Error("The café server is unreachable.")
  error.status = 0
  return error
}

export async function api(path, { method = "GET", body, token } = {}) {
  const headers = { "Content-Type": "application/json" }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  let response
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw unreachable()
  }
  const text = await response.text()
  let data = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      throw unreachable()
    }
  }
  if (!response.ok) {
    const detail = data && data.detail
    const message = typeof detail === "string" ? detail : "The request failed"
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return data
}
