import assert from "node:assert/strict"
import test from "node:test"

import { api, messageFromDetail } from "./api.js"

test("a dropped connection is reported as unreachable", async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => {
    throw new TypeError("fetch failed")
  }
  try {
    await assert.rejects(() => api("/stations"), (error) => {
      assert.equal(error.message, "The café server is unreachable.")
      assert.equal(error.status, 0)
      return true
    })
  } finally {
    globalThis.fetch = original
  }
})

test("a FastAPI validation list is shown instead of a generic failure", () => {
  assert.equal(
    messageFromDetail([
      {
        type: "string_too_short",
        loc: ["body", "password"],
        msg: "String should have at least 8 characters",
      },
    ]),
    "password: String should have at least 8 characters",
  )
  assert.equal(messageFromDetail("JWT_SECRET is not configured"), "JWT_SECRET is not configured")
  assert.equal(messageFromDetail([{ loc: ["body"] }]), "The request failed")
})
