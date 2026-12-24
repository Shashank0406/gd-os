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
    const error = new Error(messageFromDetail(data && data.detail))
    error.status = response.status
    throw error
  }
  return data
}

export function messageFromDetail(detail) {
  if (typeof detail === "string" && detail.trim()) {
    return detail
  }
  if (Array.isArray(detail)) {
    const first = detail.find((item) => item && typeof item.msg === "string" && item.msg.trim())
    if (first) {
      const field = Array.isArray(first.loc)
        ? first.loc.filter((part) => part !== "body" && typeof part === "string").join(".")
        : ""
      return field ? `${field}: ${first.msg}` : first.msg
    }
  }
  return "The request failed"
}
