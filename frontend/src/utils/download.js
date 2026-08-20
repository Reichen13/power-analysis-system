const XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

const safeFilename = (filename) => {
  const cleaned = String(filename || 'download.xlsx')
    .replace(/[<>:"/\\|?*\u0000-\u001F]/g, '_')
    .trim()
  return cleaned || 'download.xlsx'
}

const errorMessageFromBlob = async (blob) => {
  try {
    const text = await blob.text()
    const payload = JSON.parse(text)
    return payload?.message || payload?.error || ''
  } catch {
    return ''
  }
}

/**
 * Validate and download an XLSX response.
 *
 * The URL is deliberately revoked later instead of immediately after click:
 * embedded browsers may not consume the Blob until the next event loop turn.
 */
export const downloadXlsx = async (payload, filename) => {
  const blob = payload instanceof Blob
    ? payload
    : new Blob([payload], { type: XLSX_MIME })

  if (!blob.size) {
    throw new Error('服务器返回了空文件，请稍后重试')
  }

  const prefix = new Uint8Array(await blob.slice(0, 4).arrayBuffer())
  const isZip = prefix.length === 4
    && prefix[0] === 0x50
    && prefix[1] === 0x4b
    && prefix[2] === 0x03
    && prefix[3] === 0x04

  if (!isZip) {
    const serverMessage = await errorMessageFromBlob(blob)
    throw new Error(serverMessage || '服务器返回的不是有效 Excel 文件，请重新登录后重试')
  }

  const typedBlob = blob.type === XLSX_MIME
    ? blob
    : blob.slice(0, blob.size, XLSX_MIME)
  const url = window.URL.createObjectURL(typedBlob)
  const link = document.createElement('a')
  link.href = url
  link.download = safeFilename(filename)
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  link.remove()

  window.setTimeout(() => window.URL.revokeObjectURL(url), 30000)
}

export { XLSX_MIME }
