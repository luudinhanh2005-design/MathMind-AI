declare module "*.css" {
  const content: Record<string, string>;
  export default content;
}

declare module "react-katex" {
  import * as React from "react";
  export function KaTeX(props: {
    displayMode?: boolean;
    throwOnError?: boolean;
    errorColor?: string;
    output?: string;
    children?: string | React.ReactNode;
  }): React.ReactElement;
}
