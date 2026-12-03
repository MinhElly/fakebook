import { Outlet } from "react-router";
import NavBar from "@/components/navbar/NavBar";
import { useAuth } from "@/providers/AuthProvider";
import { useFriendRequestRealtime } from "@/hooks/useFriendRequestRealtime";
import FriendRequestToast from "@/components/ui/FriendRequestToast";
import SplashScreen from "@/components/ui/SplashScreen";

export default function MainLayout() {
  const { status } = useAuth();
  const {
    activeToastRequest,
    handleAcceptToast,
    handleRejectToast,
    handleCloseToast,
  } = useFriendRequestRealtime(status === "authenticated");

  if (status === "initializing") {
    return <SplashScreen />;
  }

  return (
    <div className="min-h-screen glass-canvas text-[#0F172A]">
      <NavBar />
      <div className="pt-16">
        <Outlet />
      </div>

      {/* Real-time Friend Request Toast Notification at Bottom-Left */}
      {activeToastRequest && (
        <FriendRequestToast
          request={activeToastRequest}
          onAccept={handleAcceptToast}
          onReject={handleRejectToast}
          onClose={handleCloseToast}
        />
      )}
    </div>
  );
}
