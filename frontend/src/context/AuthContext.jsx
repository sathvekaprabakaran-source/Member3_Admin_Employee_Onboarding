import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('m3_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('m3_access_token');
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get('/auth/me')
      .then((res) => {
        setUser(res.data);
        localStorage.setItem('m3_user', JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem('m3_access_token');
        localStorage.removeItem('m3_user');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const res = await api.post('/auth/login', { email, password });
    localStorage.setItem('m3_access_token', res.data.access_token);
    localStorage.setItem('m3_refresh_token', res.data.refresh_token);
    localStorage.setItem('m3_user', JSON.stringify(res.data.user));
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = () => {
    localStorage.removeItem('m3_access_token');
    localStorage.removeItem('m3_refresh_token');
    localStorage.removeItem('m3_user');
    setUser(null);
  };

  const roleName = user?.role?.name || '';
  const hasRole = (...roles) => roles.includes(roleName);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, roleName, hasRole }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
