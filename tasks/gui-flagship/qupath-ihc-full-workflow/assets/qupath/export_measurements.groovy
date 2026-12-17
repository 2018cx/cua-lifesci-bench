import qupath.lib.projects.ProjectIO
import qupath.lib.gui.tools.MeasurementExporter
import qupath.lib.objects.PathCellObject
import java.awt.image.BufferedImage

def project = ProjectIO.loadProject(new File('/home/cua/out/ihc_project/project.qpproj'), BufferedImage.class)
def entries = project.getImageList().findAll { (it.getMetadata().get('QC_Status') ?: 'pass') != 'fail' }
new File('/home/cua/out/exports').mkdirs()
def exporter = new MeasurementExporter()
    .imageList(entries)
    .exportType(PathCellObject.class)
exporter.exportMeasurements(new File('/home/cua/out/exports/ihc_measurements.csv'))
println('EXPORTED entries=' + entries.size())
