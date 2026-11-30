"use client";

import React from "react";

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  variant?: "default" | "elevated" | "accent" | "glass" | "warning";
  hoverable?: boolean;
}

export function Card({
  children,
  variant = "default",
  hoverable = false,
  className = "",
  ...props
}: CardProps) {
  const baseStyles = "rounded-2xl transition-all duration-200 border";

  const variantStyles = {
    default:
      "bg-white border-slate-200/80 shadow-xs text-slate-800",
    elevated:
      "bg-white border-slate-200 shadow-md text-slate-800",
    accent:
      "bg-gradient-to-br from-sky-50 via-white to-slate-50 border-sky-200 text-slate-900 shadow-sm",
    glass:
      "bg-white/80 backdrop-blur-md border-slate-200 text-slate-800 shadow-xs",
    warning:
      "bg-amber-50/70 border-amber-200 text-amber-950",
  };

  const hoverStyles = hoverable
    ? "hover:border-sky-300 hover:shadow-md cursor-pointer hover:-translate-y-0.5"
    : "";

  return (
    <div
      className={`${baseStyles} ${variantStyles[variant]} ${hoverStyles} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  children,
  className = "",
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`p-5 pb-3 border-b border-slate-100 flex items-center justify-between ${className}`} {...props}>
      {children}
    </div>
  );
}

export function CardTitle({
  children,
  className = "",
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3 className={`text-base font-bold text-slate-900 tracking-tight ${className}`} {...props}>
      {children}
    </h3>
  );
}

export function CardContent({
  children,
  className = "",
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`p-5 ${className}`} {...props}>
      {children}
    </div>
  );
}

export function CardFooter({
  children,
  className = "",
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`p-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500 ${className}`} {...props}>
      {children}
    </div>
  );
}
