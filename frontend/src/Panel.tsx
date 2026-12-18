import { useLayoutEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
export function Panel({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const d = ref.current!;
    const trigger = document.activeElement;
    d.showModal();
    return () => {
      d.close();
      if (trigger instanceof HTMLElement) trigger.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <div className="row">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </article>
    </dialog>
  );
}
export function Dataset() {
  return (
    <>
      <h3>California procurement</h3>
      <p>
        Department of General Services purchase order extract, distributed
        through Kaggle. Creation dates run from July 2, 2012 through June 30,
        2015.
      </p>
      <h3>346,018 line items</h3>
      <p>
        204,002 distinct orders across 111 departments. Orders combine
        department and PO number. Damaged numbers can merge unrelated orders.
        Amendments can appear in multiple periods.
      </p>
      <h3>Fiscal calendar</h3>
      <p>
        California starts its fiscal year on July 1. Q1 runs July–September and
        Q4 runs April–June. Specify calendar or fiscal periods in your question.
      </p>
      <h3>$151,243,580,498.20 net recorded</h3>
      <p>
        Recorded totals include credits and may repeat contract ceilings. They
        do not prove payment. 30 lines lack prices. Duplicate lines are
        retained. Tax, shipping and payroll amounts are unavailable.
      </p>
    </>
  );
}
export function Evaluation() {
  return (
    <>
      <p>Recorded project checks · December 18, 2026</p>
      <h3>Database benchmarks</h3>
      <p>
        20 cases checked against source controls, including ambiguity and
        coverage checks. No language model was involved.
      </p>
      <h3>Scripted agent</h3>
      <p>
        24 of 24 scenarios passed using predefined model decisions and local
        MongoDB. These test the workflow, not model accuracy.
      </p>
      <h3>Historical live evaluation</h3>
      <p>
        Gemini 3.5 Flash Lite answered three of four attempted turns correctly.
        The follow-up stopped on a provider error (503). Clarification and
        refusal cases were skipped. Other models were untested.
      </p>
    </>
  );
}
