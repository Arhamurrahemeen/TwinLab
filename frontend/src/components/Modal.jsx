import { useEffect, useId, useRef } from 'react'

/**
 * Native <dialog> modal: showModal() gives focus containment, Esc to close and an inert page
 * behind it for free. It also ties every `.field-label` to the control right after it, which is
 * how the Register / Edit forms lay out their fields, so screen readers announce real names.
 */
export default function Modal({ title, onClose, children }) {
  const ref = useRef(null)
  const id = useId()

  useEffect(() => {
    const d = ref.current
    if (!d.open) d.showModal()
    return () => d.open && d.close()
  }, [])

  // every render: fields appear/disappear with the form's state (source, sensors)
  useEffect(() => {
    ref.current.querySelectorAll('.field-label').forEach((label, i) => {
      const c = label.nextElementSibling
      if (!c?.matches('input, select, textarea')) return
      if (!c.id) c.id = `${id}-f${i}`
      label.htmlFor = c.id
      if (label.textContent.includes('*')) c.required = true
    })
  })

  return (
    <dialog
      ref={ref}
      className="modal"
      aria-labelledby={`${id}-t`}
      onCancel={(e) => { e.preventDefault(); onClose() }}
      onClick={(e) => { if (e.target === ref.current) onClose() }}
    >
      <div className="modal-header">
        <h2 className="modal-title" id={`${id}-t`}>{title}</h2>
        <button className="modal-close" onClick={onClose} aria-label="Close">
          <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M4 4 16 16M16 4 4 16" stroke="currentColor" strokeWidth="2.2" /></svg>
        </button>
      </div>
      {children}
    </dialog>
  )
}
