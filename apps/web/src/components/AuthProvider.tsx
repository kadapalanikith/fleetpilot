"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { OrganizationSummary, User } from "@fleetpilot/shared";
import { api } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  organizations: OrganizationSummary[];
  activeOrg: OrganizationSummary | null;
  loading: boolean;
  setActiveOrgId: (orgId: string) => void;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const profile = await api.me();
      setUser(profile.user);
      setOrganizations(profile.organizations);
      setActiveOrgIdState((prev) => {
        if (prev && profile.organizations.some((org) => org.id === prev)) {
          return prev;
        }
        return profile.organizations[0]?.id ?? null;
      });
    } catch {
      setUser(null);
      setOrganizations([]);
      setActiveOrgIdState(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const setActiveOrgId = useCallback((orgId: string) => {
    setActiveOrgIdState(orgId);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
      setOrganizations([]);
      setActiveOrgIdState(null);
    }
  }, []);

  const activeOrg = useMemo(
    () => organizations.find((org) => org.id === activeOrgId) ?? organizations[0] ?? null,
    [organizations, activeOrgId]
  );

  const value = useMemo(
    () => ({
      user,
      organizations,
      activeOrg,
      loading,
      setActiveOrgId,
      refreshSession,
      logout,
    }),
    [user, organizations, activeOrg, loading, setActiveOrgId, refreshSession, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
