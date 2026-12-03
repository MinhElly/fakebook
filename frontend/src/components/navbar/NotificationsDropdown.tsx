import Dropdown from "@/components/ui/Dropdown";
import FeatureEmptyState from "@/components/ui/FeatureEmptyState";

export default function NotificationsDropdown() {
  return (
    <Dropdown className="w-[min(380px,calc(100vw-24px))]">
      <div className="border-b glass-divider px-4 py-3.5">
        <h2 className="text-lg font-bold tracking-[-0.02em] text-[#0F172A]">Thông báo</h2>
      </div>
      <FeatureEmptyState
        compact
        title="Chưa có thông báo"
        description="Thông báo mới sẽ xuất hiện sau khi dịch vụ thông báo được kết nối."
      />
    </Dropdown>
  );
}
