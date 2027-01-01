import com.sun.source.tree.*;
import com.sun.source.util.*;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.tools.*;
import javax.xml.parsers.DocumentBuilderFactory;

/**
 * Every platform call in the sources that is newer than the app's lowest Android and that nothing keeps from running there (test_android_min_api.py):
 *     java MinApiScan.java &lt;min API&gt; &lt;android.jar&gt; &lt;api-versions.xml&gt; &lt;file with one source path a line&gt;
 * javac reads the sources and says which method each call is (the libraries and generated classes need not be there: what they declare stays unknown, the
 * platform's calls do not). What counts as a check: an if, ?:, &amp;&amp; or || on Build.VERSION.SDK_INT around the call, a return, throw or continue before it on the
 * older versions, a boolean or one-line method that is such a check, a catch of the LinkageError, a class that itself needs the newer Android, and a method
 * of this app that is only called where the version was checked. Prints "path:line: API n class.method".
 */
public final class MinApiScan {
    static int min;
    static Trees trees;
    static javax.lang.model.util.Types types;
    static javax.lang.model.util.Elements elements;

    // ---- api-versions.xml ----
    static final class Api { int since; final List<String> supers = new ArrayList<>(); final Map<String, Integer> members = new HashMap<>(); }
    static final Map<String, Api> APIS = new HashMap<>();

    static int level(String s, int otherwise) { return s.isEmpty() ? otherwise : Integer.parseInt(s.split("\\.")[0]); }

    static void table(File f) throws Exception {
        org.w3c.dom.NodeList all = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(f).getElementsByTagName("class");
        for (int i = 0; i < all.getLength(); i++) {
            org.w3c.dom.Element c = (org.w3c.dom.Element) all.item(i);
            Api a = new Api();
            a.since = level(c.getAttribute("since"), 1);
            for (org.w3c.dom.Node n = c.getFirstChild(); n != null; n = n.getNextSibling()) {
                if (!(n instanceof org.w3c.dom.Element)) continue;
                org.w3c.dom.Element e = (org.w3c.dom.Element) n;
                if (e.getTagName().equals("extends") || e.getTagName().equals("implements")) a.supers.add(e.getAttribute("name"));
                else a.members.put(e.getAttribute("name"), Math.max(a.since, level(e.getAttribute("since"), a.since)));
            }
            APIS.put(c.getAttribute("name"), a);
        }
    }

    /** The lowest API at which the class has the member, itself or inherited; 0: not known */
    static int since(String cls, String member, Set<String> seen) {
        Api a = APIS.get(cls);
        if (a == null || !seen.add(cls)) return 0;
        int best = a.members.getOrDefault(member, 0);
        for (String s : a.supers) {
            int v = since(s, member, seen);
            if (v > 0) { v = Math.max(v, a.since); best = best == 0 ? v : Math.min(best, v); }
        }
        return best;
    }

    static String desc(TypeMirror t) {
        t = types.erasure(t);
        switch (t.getKind()) {
            case BOOLEAN: return "Z"; case BYTE: return "B"; case SHORT: return "S"; case INT: return "I"; case LONG: return "J"; case CHAR: return "C"; case FLOAT: return "F"; case DOUBLE: return "D"; case VOID: return "V";
            case ARRAY: return "[" + desc(((ArrayType) t).getComponentType());
            case DECLARED: return "L" + name((TypeElement) ((DeclaredType) t).asElement()) + ";";
            default: return "?";
        }
    }
    static String name(TypeElement e) { return elements.getBinaryName(e).toString().replace('.', '/'); }

    // ---- What a condition says about the version ----

    /** The lowest API the phone has when the condition is {true, false}; the APK's lowest when it says nothing */
    static int[] bounds(ExpressionTree x, TreePath at, int depth) {
        int[] none = {min, min};
        if (x == null || depth > 6) return none;
        if (x instanceof ParenthesizedTree) return bounds(((ParenthesizedTree) x).getExpression(), at, depth);
        if (x instanceof UnaryTree && x.getKind() == Tree.Kind.LOGICAL_COMPLEMENT) { int[] b = bounds(((UnaryTree) x).getExpression(), at, depth); return new int[] {b[1], b[0]}; }
        if (x instanceof BinaryTree) {
            BinaryTree b = (BinaryTree) x;
            Tree.Kind k = b.getKind();
            if (k == Tree.Kind.CONDITIONAL_AND || k == Tree.Kind.CONDITIONAL_OR) {
                int[] l = bounds(b.getLeftOperand(), at, depth), r = bounds(b.getRightOperand(), at, depth);
                return k == Tree.Kind.CONDITIONAL_AND ? new int[] {Math.max(l[0], r[0]), Math.min(l[1], r[1])} : new int[] {Math.min(l[0], r[0]), Math.max(l[1], r[1])};
            }
            boolean left = sdk(b.getLeftOperand(), at, 0), right = sdk(b.getRightOperand(), at, 0);
            if (left == right) return none;
            Integer n = number(left ? b.getRightOperand() : b.getLeftOperand(), at);
            if (n == null) return none;
            if (right) k = k == Tree.Kind.LESS_THAN ? Tree.Kind.GREATER_THAN : k == Tree.Kind.GREATER_THAN ? Tree.Kind.LESS_THAN : k == Tree.Kind.LESS_THAN_EQUAL ? Tree.Kind.GREATER_THAN_EQUAL
                    : k == Tree.Kind.GREATER_THAN_EQUAL ? Tree.Kind.LESS_THAN_EQUAL : k;
            switch (k) {
                case GREATER_THAN_EQUAL: return new int[] {Math.max(min, n), min};
                case GREATER_THAN: return new int[] {Math.max(min, n + 1), min};
                case LESS_THAN: return new int[] {min, Math.max(min, n)};
                case LESS_THAN_EQUAL: return new int[] {min, Math.max(min, n + 1)};
                case EQUAL_TO: return new int[] {Math.max(min, n), min};
                default: return none;
            }
        }
        Element e = element(at, x);
        if (e instanceof VariableElement) {   // final boolean T = SDK_INT >= 33
            TreePath p = trees.getPath(e);
            if (p != null && p.getLeaf() instanceof VariableTree && (e.getModifiers().contains(Modifier.FINAL) || e.getKind() == ElementKind.LOCAL_VARIABLE)) return bounds(((VariableTree) p.getLeaf()).getInitializer(), p, depth + 1);
        }
        if (e instanceof ExecutableElement) {   // static boolean there() { return SDK_INT >= 31; }
            TreePath p = trees.getPath(e);
            if (p != null && p.getLeaf() instanceof MethodTree && ((MethodTree) p.getLeaf()).getBody() != null) {
                List<? extends StatementTree> s = ((MethodTree) p.getLeaf()).getBody().getStatements();
                int first = min;   // if (SDK_INT < 31) return false; before the end: true only from 31
                for (StatementTree one : s) {
                    if (one instanceof IfTree && ((IfTree) one).getElseStatement() == null && returnsFalse(((IfTree) one).getThenStatement())) first = Math.max(first, bounds(((IfTree) one).getCondition(), p, depth + 1)[1]);
                    else if (one instanceof ReturnTree) { int[] b = bounds(((ReturnTree) one).getExpression(), p, depth + 1); return new int[] {Math.max(first, b[0]), s.size() == 1 ? b[1] : min}; }
                }
                if (first > min && s.get(s.size() - 1) instanceof TryTree) return new int[] {first, min};
            }
        }
        return none;
    }
    static boolean returnsFalse(StatementTree s) {
        if (s instanceof BlockTree && ((BlockTree) s).getStatements().size() == 1) s = ((BlockTree) s).getStatements().get(0);
        return s instanceof ReturnTree && "false".equals(String.valueOf(((ReturnTree) s).getExpression()));
    }

    /** The subtree's element; the path of a tree in another method is its own */
    static Element element(TreePath at, ExpressionTree x) {
        if (x instanceof MethodInvocationTree) x = ((MethodInvocationTree) x).getMethodSelect();
        if (!(x instanceof IdentifierTree || x instanceof MemberSelectTree)) return null;
        return trees.getElement(new TreePath(at, x));
    }
    static boolean sdk(ExpressionTree x, TreePath at, int depth) {
        if (x instanceof ParenthesizedTree) return sdk(((ParenthesizedTree) x).getExpression(), at, depth);
        Element e = element(at, x);
        if (!(e instanceof VariableElement) || depth > 3) return false;
        if (e.getSimpleName().contentEquals("SDK_INT")) return true;
        TreePath p = trees.getPath(e);   // static final int SDK = Build.VERSION.SDK_INT
        return p != null && p.getLeaf() instanceof VariableTree && e.getModifiers().contains(Modifier.FINAL) && ((VariableTree) p.getLeaf()).getInitializer() != null && sdk(((VariableTree) p.getLeaf()).getInitializer(), p, depth + 1);
    }
    static Integer number(ExpressionTree x, TreePath at) {
        if (x instanceof LiteralTree && ((LiteralTree) x).getValue() instanceof Integer) return (Integer) ((LiteralTree) x).getValue();
        Element e = element(at, x);
        Object v = e instanceof VariableElement ? ((VariableElement) e).getConstantValue() : null;
        return v instanceof Integer ? (Integer) v : null;
    }

    static boolean leaves(StatementTree s) {
        if (s instanceof BlockTree) { List<? extends StatementTree> l = ((BlockTree) s).getStatements(); return !l.isEmpty() && leaves(l.get(l.size() - 1)); }
        return s instanceof ReturnTree || s instanceof ThrowTree || s instanceof ContinueTree || s instanceof BreakTree;
    }

    /** The lowest API the phone has at this place within its method (the class's own need counts too); 1000: what a missing call throws is caught */
    static int here(TreePath p) {
        int b = min;
        for (TreePath c = p, up = p.getParentPath(); up != null; c = up, up = up.getParentPath()) {
            Tree t = up.getLeaf(), from = c.getLeaf();
            if (t instanceof IfTree) { int[] x = bounds(((IfTree) t).getCondition(), up, 0); if (from == ((IfTree) t).getThenStatement()) b = Math.max(b, x[0]); else if (from == ((IfTree) t).getElseStatement()) b = Math.max(b, x[1]); }
            else if (t instanceof ConditionalExpressionTree) { ConditionalExpressionTree q = (ConditionalExpressionTree) t; int[] x = bounds(q.getCondition(), up, 0); if (from == q.getTrueExpression()) b = Math.max(b, x[0]); else if (from == q.getFalseExpression()) b = Math.max(b, x[1]); }
            else if (t instanceof BinaryTree && from == ((BinaryTree) t).getRightOperand()) {
                if (t.getKind() == Tree.Kind.CONDITIONAL_AND) b = Math.max(b, bounds(((BinaryTree) t).getLeftOperand(), up, 0)[0]);
                else if (t.getKind() == Tree.Kind.CONDITIONAL_OR) b = Math.max(b, bounds(((BinaryTree) t).getLeftOperand(), up, 0)[1]);
            } else if (t instanceof BlockTree || t instanceof CaseTree) {
                List<? extends StatementTree> l = t instanceof BlockTree ? ((BlockTree) t).getStatements() : ((CaseTree) t).getStatements();
                if (l != null) for (StatementTree s : l) {
                    if (s == from) break;
                    if (s instanceof IfTree && ((IfTree) s).getElseStatement() == null && leaves(((IfTree) s).getThenStatement())) b = Math.max(b, bounds(((IfTree) s).getCondition(), up, 0)[1]);
                }
            } else if (t instanceof TryTree && (from == ((TryTree) t).getBlock() || ((TryTree) t).getResources().contains(from))) {
                for (CatchTree k : ((TryTree) t).getCatches()) {
                    String w = k.getParameter().getType().toString();
                    for (String one : w.split("\\|")) if (one.trim().matches("(java\\.lang\\.)?(Throwable|Error|LinkageError|IncompatibleClassChangeError|NoSuchMethodError|NoClassDefFoundError)")) b = 1000;
                }
            } else if (t instanceof ClassTree) {
                Element e = trees.getElement(up);
                if (e instanceof TypeElement) b = Math.max(b, needs((TypeElement) e));
            }
        }
        return b;
    }
    /** A class that extends or implements one that came later loads only there */
    static int needs(TypeElement e) {
        int b = min;
        List<TypeMirror> s = new ArrayList<>(e.getInterfaces());
        s.add(e.getSuperclass());
        for (TypeMirror m : s) if (m.getKind() == TypeKind.DECLARED) { Api a = APIS.get(name((TypeElement) ((DeclaredType) m).asElement())); if (a != null) b = Math.max(b, a.since); }
        return b;
    }

    // ---- The calls ----
    static final class Use { String where, what; int api, here; Element in; }
    static final List<Use> USES = new ArrayList<>();
    static final Map<Element, List<Use>> CALLS = new HashMap<>();   // this app's methods: where each is called

    /** The method the place is in; the class, for a constructor or a field's first value (both run when one is made); null for a static one */
    static Element method(TreePath p) {
        boolean fixed = false;
        for (; p != null; p = p.getParentPath()) {
            Tree t = p.getLeaf();
            if (t instanceof MethodTree) { Element e = trees.getElement(p); return e != null && e.getKind() == ElementKind.CONSTRUCTOR ? e.getEnclosingElement() : e; }
            if (t instanceof VariableTree && ((VariableTree) t).getModifiers().getFlags().contains(Modifier.STATIC) || t instanceof BlockTree && ((BlockTree) t).isStatic()) fixed = true;
            if (t instanceof ClassTree) return fixed ? null : trees.getElement(p);
        }
        return null;
    }

    static final class Scan extends TreePathScanner<Void, Void> {
        private void use(Element e, TypeMirror on) {
            if (e == null || !(e.getEnclosingElement() instanceof TypeElement)) return;
            TypeElement owner = (TypeElement) e.getEnclosingElement();
            Use u = new Use();
            CompilationUnitTree cu = getCurrentPath().getCompilationUnit();
            long pos = trees.getSourcePositions().getStartPosition(cu, getCurrentPath().getLeaf());
            u.where = new File(cu.getSourceFile().toUri()).getPath().replace('\\', '/') + ":" + cu.getLineMap().getLineNumber(pos);
            u.in = method(getCurrentPath());
            if (e.getKind() == ElementKind.CONSTRUCTOR && trees.getPath(owner) != null) { u.here = here(getCurrentPath()); CALLS.computeIfAbsent(owner, k -> new ArrayList<>()).add(u); return; }   // a class of the app: where one is made
            if (trees.getPath(e) != null) { if (e instanceof ExecutableElement) { u.here = here(getCurrentPath()); CALLS.computeIfAbsent(e, k -> new ArrayList<>()).add(u); } return; }
            String member;
            if (e instanceof ExecutableElement) {
                StringBuilder s = new StringBuilder(e.getSimpleName()).append('(');
                for (VariableElement v : ((ExecutableElement) e).getParameters()) s.append(desc(v.asType()));
                member = s.append(')').append(desc(((ExecutableElement) e).getReturnType())).toString();
            } else {
                if (!e.getKind().isField() || ((VariableElement) e).getConstantValue() != null) return;   // a constant is in the APK itself
                member = e.getSimpleName().toString();
            }
            String cls = name(owner);
            int api = 0;
            if (on != null && on.getKind() == TypeKind.DECLARED) api = since(name((TypeElement) ((DeclaredType) on).asElement()), member, new HashSet<>());
            if (api == 0) api = since(cls, member, new HashSet<>());
            if (api <= min) return;
            u.api = api; u.what = cls + "." + e.getSimpleName(); u.here = here(getCurrentPath());
            USES.add(u);
        }
        private TypeMirror receiver(ExpressionTree x) { return x instanceof MemberSelectTree ? trees.getTypeMirror(new TreePath(getCurrentPath(), ((MemberSelectTree) x).getExpression())) : null; }
        @Override public Void visitMethodInvocation(MethodInvocationTree t, Void v) { use(element(getCurrentPath(), t), receiver(t.getMethodSelect())); return super.visitMethodInvocation(t, v); }
        @Override public Void visitNewClass(NewClassTree t, Void v) {
            Element e = trees.getElement(getCurrentPath());
            if (t.getClassBody() == null) use(e, null);
            return super.visitNewClass(t, v);
        }
        @Override public Void visitMemberReference(MemberReferenceTree t, Void v) { use(trees.getElement(getCurrentPath()), null); return super.visitMemberReference(t, v); }
        @Override public Void visitMemberSelect(MemberSelectTree t, Void v) {
            Element e = trees.getElement(getCurrentPath());
            if (e instanceof VariableElement && e.getEnclosingElement() instanceof TypeElement && trees.getPath(e) == null) use(e, receiver(t));
            return super.visitMemberSelect(t, v);
        }
    }

    /** The lowest API at which this app's method runs: of every place that calls it, when it is the app's alone (Android calls an override whenever it likes) */
    static int called(Element m, Set<Element> on) {
        if (m == null) return min;
        if (!on.add(m)) return 1000;   // a method that calls itself adds nothing
        List<Use> l = CALLS.get(m);
        int b = 1000;
        if (l == null || overrides(m)) b = min;
        else for (Use u : l) { b = Math.min(b, Math.max(u.here, u.in == null ? min : called(u.in, on))); if (b <= min) break; }
        on.remove(m);
        return b;
    }
    static boolean overrides(Element m) { for (AnnotationMirror a : m.getAnnotationMirrors()) if (a.getAnnotationType().toString().equals("java.lang.Override")) return true; return false; }

    public static void main(String[] a) throws Exception {
        min = Integer.parseInt(a[0]);
        table(new File(a[2]));
        JavaCompiler c = ToolProvider.getSystemJavaCompiler();
        StandardJavaFileManager fm = c.getStandardFileManager(null, null, StandardCharsets.UTF_8);
        List<File> src = new ArrayList<>();
        for (String s : Files.readAllLines(Paths.get(a[3]), StandardCharsets.UTF_8)) if (!s.isEmpty()) src.add(new File(s));
        JavacTask t = (JavacTask) c.getTask(null, fm, d -> { }, Arrays.asList("-proc:none", "-nowarn", "-Xmaxerrs", "1", "-cp", a[1], "-XDshould-stop.ifError=FLOW"), null, fm.getJavaFileObjectsFromFiles(src));
        trees = Trees.instance(t); types = t.getTypes(); elements = t.getElements();
        List<CompilationUnitTree> units = new ArrayList<>();
        for (CompilationUnitTree u : t.parse()) units.add(u);
        t.analyze();
        int calls = 0;
        for (CompilationUnitTree u : units) new Scan().scan(u, null);
        for (List<Use> l : CALLS.values()) calls += l.size();
        for (Use u : USES) if (Math.max(u.here, u.in == null ? min : called(u.in, new HashSet<>())) < u.api) System.out.println(u.where + ": API " + u.api + " " + u.what);
        System.out.println("read " + units.size() + " files, " + calls + " calls of their own, " + USES.size() + " newer than API " + min);
    }
}
