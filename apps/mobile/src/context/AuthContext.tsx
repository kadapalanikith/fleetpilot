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
import { mobileApi } from "@/services/api";
import { tokenStorage } from "@/services/storage";

interface MobileAuthContextValue {
  user: User | null;
  organizations: OrganizationSummary[];
  activeOrg: OrganizationSummary | null;
  loading: boolean;
  setActiveOrgId: (id: string) => void;
  refreshSession: () => Promise<void>;
  signIn: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  createOrganization: (name: string, slug: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<MobileAuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const token = await tokenStorage.getAccessToken();
      if (!token) {
        setUser(null);
        setOrganizations([]);
        setActiveOrgIdState(null);
        return;
      }
      const profile = await mobileApi.me();
      setUser(profile.user);
      setOrganizations(profile.organizations);
      setActiveOrgIdState((prev) => {
        if (prev && profile.organizations.some((org) => org.id === prev)) {
          return prev;
        }
        return profile.organizations[0]?.id ?? null;
      });
    } catch {
      await tokenStorage.clearTokens();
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

  const signIn = useCallback(
    async (email: string, password: string) => {
      await mobileApi.login({ email, password });
      await refreshSession();
    },
    [refreshSession]
  );

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      await mobileApi.register({ full_name: fullName, email, password });
      await refreshSession();
    },
    [refreshSession]
  );

  const createOrganization = useCallback(
    async (name: string, slug: string) => {
      const org = await mobileApi.createOrganization({ name, slug });
      await refreshSession();
      setActiveOrgIdState(org.id);
    },
    [refreshSession]
  );

  const signOut = useCallback(async () => {
    await mobileApi.logout();
    setUser(null);
    setOrganizations([]);
    setActiveOrgIdState(null);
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
      setActiveOrgId: setActiveOrgIdState,
      refreshSession,
      signIn,
      register,
      createOrganization,
      signOut,
    }),
    [
      user,
      organizations,
      activeOrg,
      loading,
      refreshSession,
      signIn,
      register,
      createOrganization,
      signOut,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): MobileAuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
