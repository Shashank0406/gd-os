import assert from "node:assert/strict"
import test from "node:test"

import { api } from "./api.js"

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
