import Dropdown from "@/components/ui/Dropdown";
import FeatureEmptyState from "@/components/ui/FeatureEmptyState";

export default function MessagesDropdown() {
  return (
    <Dropdown className="w-[min(360px,calc(100vw-24px))]">
      <div className="border-b glass-divider px-4 py-3.5">
        <h2 className="text-lg font-bold tracking-[-0.02em] text-[#0F172A]">Tin nhắn</h2>
      </div>
      <FeatureEmptyState
        compact
        title="Chưa có cuộc trò chuyện"
        description="Tin nhắn sẽ xuất hiện khi dịch vụ Messenger được kết nối."
      />
    </Dropdown>
  );
}
