import FeatureEmptyState from "@/components/ui/FeatureEmptyState";

export default function Stories() {
  return <section className="mb-3 rounded-2xl glass-card" aria-label="Tin"><FeatureEmptyState compact title="Chưa có tin để hiển thị" description="Tin sẽ xuất hiện tại đây sau khi dịch vụ stories được kết nối." /></section>;
}
