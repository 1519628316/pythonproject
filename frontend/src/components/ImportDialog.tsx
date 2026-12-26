import { useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  FileText,
  LoaderCircle,
  UploadCloud,
  X,
} from 'lucide-react'
import { importDocument } from '../api'
import type { ImportResponse } from '../types'

export default function ImportDialog({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<ImportResponse | null>(null)

  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal()
    else if (!open && dialog.current?.open) dialog.current.close()
  }, [open])

  function choose(next: File | undefined) {
    if (!next || busy) return
    setError('')
    setResult(null)
    setFile(null)
    if (!/\.(pdf|md)$/i.test(next.name)) {
      setError('请选择 PDF 或 Markdown 文件')
      return
    }
    if (!next.size) {
      setError('文件不能为空')
      return
    }
    setFile(next)
  }

  async function upload() {
    if (!file || busy) return
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await importDocument(file))
    } catch (error) {
      setError(error instanceof Error ? error.message : '文档导入失败')
    } finally {
      setBusy(false)
    }
  }

  function close() {
    if (busy) return
    setFile(null)
    setResult(null)
    setError('')
    onClose()
  }

  return (
    <dialog
      ref={dialog}
      className="import-dialog"
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
      onClick={(event) => {
        if (event.target === dialog.current) close()
      }}
    >
      <div className="dialog-content">
        <div className="dialog-header">
          <div className="dialog-icon">
            <UploadCloud size={23} />
          </div>
          <button
            className="icon-button"
            aria-label="关闭导入窗口"
            onClick={close}
            disabled={busy}
          >
            <X size={20} />
          </button>
        </div>
        <h2>导入知识库</h2>
        <p>上传产品说明书或商品资料，系统将自动解析并建立检索索引。</p>
        <input
          ref={input}
          className="visually-hidden"
          type="file"
          accept=".pdf,.md"
          aria-label="选择知识库文件"
          onChange={(event) => {
            choose(event.target.files?.[0])
            event.target.value = ''
          }}
        />
        <button
          className={`dropzone ${dragging ? 'dragging' : ''}`}
          disabled={busy}
          onClick={() => input.current?.click()}
          onDragOver={(event) => {
            event.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDragging(false)
            choose(event.dataTransfer.files[0])
          }}
        >
          <UploadCloud size={29} strokeWidth={1.5} />
          <strong>点击选择或拖入文件</strong>
          <span>支持 PDF、Markdown</span>
        </button>
        {file && (
          <div className="upload-file">
            <FileText size={21} />
            <div>
              <strong>{file.name}</strong>
              <small>{(file.size / 1024).toFixed(1)} KB</small>
            </div>
            <button
              className="icon-button"
              aria-label="移除文件"
              disabled={busy}
              onClick={() => {
                setFile(null)
                setResult(null)
                setError('')
              }}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {busy && (
          <div className="upload-progress" role="status">
            <LoaderCircle className="spin" size={17} />{' '}
            正在解析文件并写入知识库，请稍候…
          </div>
        )}
        {error && (
          <div className="message-error" role="alert">
            {error}
          </div>
        )}
        {result && (
          <div className="upload-success" role="status">
            <CheckCircle2 size={21} />
            <div>
              <strong>导入成功</strong>
              <span>
                {result.item_name} · {result.chunk_count} 个文档片段
              </span>
            </div>
          </div>
        )}
        <div className="dialog-footer">
          <button className="secondary" disabled={busy} onClick={close}>
            {result ? '关闭' : '取消'}
          </button>
          <button
            className="primary"
            disabled={!file || busy || !!result}
            onClick={() => void upload()}
          >
            {busy ? (
              <LoaderCircle className="spin" size={16} />
            ) : (
              <UploadCloud size={16} />
            )}{' '}
            {busy ? '导入中' : '开始导入'}
          </button>
        </div>
      </div>
    </dialog>
  )
}
