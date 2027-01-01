package dev.nxnative.android;

/** AskDev (Ask the developer) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_ask_dev.py. */
public final class AskDevJvmTest {
    public static void main(String[] args) {
        System.out.println("body\t" + AskDev.sendBody("controls", "es", "  ¿Cómo uso /storage/emulated/0/mando.cfg?\n", "Phone X\nAdreno 750", "l\"1"));
        System.out.println("nolog\t" + AskDev.sendBody(null, "", "hola", null, ""));
        StringBuilder longDevice = new StringBuilder();
        for (int i = 0; i < 300; i++) longDevice.append('d');
        System.out.println("device\t" + AskDev.sendBody("other", "en", "abc", longDevice.toString(), null).contains("\"device\":\"" + longDevice.substring(0, AskDev.DEVICE_MAX) + "\""));
        for (String[] s : new String[][] {{"Phone X\nAdreno 750", "es"}, {longDevice.toString(), ""}})   // the window's text and the request with the same things
            System.out.println("sent" + s[1] + "\t" + AskDev.about(s[0], "Idioma", s[1]).replace("\n", "|") + "\t" + AskDev.sendBody("start", s[1], "abc", s[0], "l"));
        StringBuilder longQ = new StringBuilder();
        for (int i = 0; i < 2001; i++) longQ.append('q');
        System.out.println("missing\t" + AskDev.missing(null, "hola") + "|" + AskDev.missing("start", " hi ") + "|" + AskDev.missing("start", longQ.toString()) + "|" + AskDev.missing("start", "hola"));
        System.out.println("topics\t" + AskDev.topic(0) + " " + AskDev.topic(AskDev.TOPICS.length - 1) + " " + AskDev.topic(-1) + " " + AskDev.topic(AskDev.TOPICS.length));
        String reply = "{\"number\":42,\"url\":\"https://github.com/o/r/issues/42\",\"key\":\"0123456789abcdef0123456789abcdef\"}";
        System.out.println("reply\t" + AskDev.number(reply) + " " + AskDev.key(reply) + " " + AskDev.key("{\"number\":42}") + " " + AskDev.number(null));
    }
}
