interface Props {
  title: string;
  description: string;
  compact?: boolean;
}

export default function FeatureEmptyState({ title, description, compact = false }: Props) {
  return (
    <div
      className={`flex flex-col items-center justify-center text-center ${
        compact ? "px-5 py-8" : "min-h-48 px-6 py-10"
      }`}
      role="status"
    >
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#0F62FE]/10 text-[#0F62FE] ring-1 ring-[#0F62FE]/15">
        <svg className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.9" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 7.5A2.5 2.5 0 0 1 6.5 5h11A2.5 2.5 0 0 1 20 7.5v9a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 16.5v-9Z" strokeLinecap="round" strokeLinejoin="round" />
          <path d="m4.5 13 4.2 0a1 1 0 0 1 .9.55l.4.9a1 1 0 0 0 .9.55h2.2a1 1 0 0 0 .9-.55l.4-.9a1 1 0 0 1 .9-.55l4.2 0" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      <p className="font-semibold text-[#0F172A]">{title}</p>
      <p className="mt-1 max-w-[34rem] text-sm leading-5 text-[#526075]">{description}</p>
    </div>
  );
}
