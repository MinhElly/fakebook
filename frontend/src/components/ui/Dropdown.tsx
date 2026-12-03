interface DropdownProps {
  children: React.ReactNode;
  className?: string;
}

export default function Dropdown({ children, className = "" }: DropdownProps) {
  return (
    <div
      className={`absolute top-[calc(100%+10px)] right-0 glass-dropdown rounded-2xl z-50 overflow-hidden animate-glass-dropdown ${className}`}
    >
      {children}
    </div>
  );
}
