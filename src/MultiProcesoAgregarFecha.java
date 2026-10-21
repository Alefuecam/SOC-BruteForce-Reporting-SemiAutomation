class CsvTask implements Runnable {

    private final String inputFile;
    private final String outputFile;

    public CsvTask(String inputFile, String outputFile) {
        this.inputFile = inputFile;
        this.outputFile = outputFile;
    }

    @Override
    public void run() {
        AgregarFecha.procesar(inputFile, outputFile);
    }
}

public class MultiProcesoAgregarFecha {

    public static void main(String[] args) throws InterruptedException {

        Thread t1 = new Thread(
                new CsvTask("ID4625.csv", "ID-4625-(Intento de Inicio de Sesión Fallido).csv"));

        Thread t2 = new Thread(
                new CsvTask("ID4776.csv", "ID-4776-(Validación de Credenciales NTLM).csv"));

        Thread t3 = new Thread(
                new CsvTask("ID4740.csv", "ID-4740-(Bloqueo de Cuenta).csv"));

        t1.start();
        t2.start();
        t3.start();

        // optional: wait until all finish
        t1.join();
        t2.join();
        t3.join();

        System.out.println("Se procesaron todos los CSV.");
    }
}