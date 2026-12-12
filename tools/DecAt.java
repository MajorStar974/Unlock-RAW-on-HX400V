import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.Function;
import ghidra.program.model.lang.Register;
import ghidra.program.disassemble.Disassembler;
import ghidra.app.decompiler.*;
import ghidra.util.task.ConsoleTaskMonitor;
import java.math.BigInteger;

// args: offset_fichier_hex[:longueur_hex]  (code Thumb, base image ajoutée)
public class DecAt extends GhidraScript {
    public void run() throws Exception {
        long base = currentProgram.getImageBase().getOffset();
        Register tmode = currentProgram.getProgramContext().getRegister("TMode");
        DecompInterface d = new DecompInterface();
        d.setOptions(new DecompileOptions());
        d.openProgram(currentProgram);
        for (String a : getScriptArgs()) {
            String[] p = a.split(":");
            long off = Long.parseLong(p[0], 16) & ~1L;
            long len = p.length > 1 ? Long.parseLong(p[1], 16) : 0x600;
            Address s = toAddr(base + off), e = s.add(len);
            AddressSet set = new AddressSet(s, e);
            clearListing(s, e);
            currentProgram.getProgramContext().setValue(tmode, s, e, BigInteger.ONE);
            Disassembler dis = Disassembler.getDisassembler(currentProgram, new ConsoleTaskMonitor(), null);
            dis.disassemble(s, set, true);
            Function f = getFunctionAt(s);
            if (f == null) f = createFunction(s, null);
            println("##### fonction @ " + s + " : " + f);
            if (f == null) continue;
            DecompileResults r = d.decompileFunction(f, 180, new ConsoleTaskMonitor());
            println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "decompile failed: " + r.getErrorMessage());
        }
        d.dispose();
    }
}
