import { lazy, Suspense, type ReactNode } from "react";
import RequireAuth from "@/components/RequireAuth";
import { createBrowserRouter, Navigate } from "react-router";
import CommunityLayout from "@/layouts/CommunityLayout";
import RequireAdmin from "@/components/RequireAdmin";
import HomePage from "@/pages/HomePage";
import SplashScreen from "@/components/ui/SplashScreen";

const AdminLayout = lazy(() => import("@/layouts/AdminLayout"));
const AdminPage = lazy(() => import("@/pages/admin/AdminPage"));
const ProfilePage = lazy(() => import("@/pages/ProfilePage"));
const FriendsPage = lazy(() => import("@/pages/FriendsPage"));
const UserProfilePage = lazy(() => import("@/pages/UserProfilePage"));
const SearchPage = lazy(() => import("@/pages/SearchPage"));
const LoginPage = lazy(() => import("@/pages/LoginPage"));
const RegisterPage = lazy(() => import("@/pages/RegisterPage"));
const SavedPage = lazy(() => import("@/pages/SavedPage"));

function withRouteSuspense(node: ReactNode) {
  return <Suspense fallback={<SplashScreen />}>{node}</Suspense>;
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <CommunityLayout />,
    children: [
      { index: true, Component: HomePage },
      { path: "feed/friends", element: <Navigate to="/" replace /> },
      { path: "profile", element: <RequireAuth>{withRouteSuspense(<ProfilePage />)}</RequireAuth> },
      { path: "friends", element: <RequireAuth>{withRouteSuspense(<FriendsPage />)}</RequireAuth> },
      { path: "search", element: <RequireAuth>{withRouteSuspense(<SearchPage />)}</RequireAuth> },
      { path: "profile/:userId", element: withRouteSuspense(<UserProfilePage />) },
      { path: "saved", element: <RequireAuth>{withRouteSuspense(<SavedPage />)}</RequireAuth> },
    ],
  },
  {
    path: "/admin",
    element: <RequireAuth><RequireAdmin>{withRouteSuspense(<AdminLayout />)}</RequireAdmin></RequireAuth>,
    children: [
      { index: true, element: withRouteSuspense(<AdminPage area="overview" />) },
      { path: "users", element: withRouteSuspense(<AdminPage area="users" />) },
      { path: "admins", element: withRouteSuspense(<AdminPage area="admins" />) },
      { path: "posts", element: withRouteSuspense(<AdminPage area="posts" />) },
      { path: "comments", element: withRouteSuspense(<AdminPage area="comments" />) },
      { path: "audit", element: withRouteSuspense(<AdminPage area="audit" />) },
    ],
  },
  { path: "/login", element: withRouteSuspense(<LoginPage />) },
  { path: "/register", element: withRouteSuspense(<RegisterPage />) },
]);
