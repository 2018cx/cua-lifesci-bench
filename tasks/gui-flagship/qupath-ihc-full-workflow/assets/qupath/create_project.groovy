import qupath.lib.projects.Projects
import qupath.lib.images.servers.ImageServers
import java.awt.image.BufferedImage

def dataDir = new File('/home/cua/data')
def outDir = new File('/home/cua/out/ihc_project')
if (outDir.exists()) outDir.deleteDir()
outDir.mkdirs()
def project = Projects.createProject(outDir, BufferedImage.class)
def lines = new File(dataDir, 'cases.csv').readLines().findAll { it.trim() }
def header = lines[0].split(',') as List
int idxImage = header.indexOf('Image')
int idxCase = header.indexOf('CaseID')
int idxTissue = header.indexOf('Tissue')
int idxMarker = header.indexOf('Marker')
int idxQc = header.indexOf('qc_status')
int idxReason = header.indexOf('qc_reason')
for (int i = 1; i < lines.size(); i++) {
    def cols = lines[i].split(',') as List
    def rel = cols[idxImage].trim()
    def name = new File(rel).name.replace('.tif', '')
    def f = new File(dataDir, rel)
    def server = ImageServers.buildServer(f.toURI())
    def entry = project.addImage(server.getBuilder())
    entry.setImageName(name)
    entry.getMetadata().put('CaseID', cols[idxCase].trim())
    entry.getMetadata().put('Tissue', cols[idxTissue].trim())
    entry.getMetadata().put('Marker', cols[idxMarker].trim())
    entry.getMetadata().put('QC_Status', cols[idxQc].trim())
    entry.getMetadata().put('QC_Reason', cols[idxReason].trim())
    server.close()
}
project.syncChanges()
println('PROJECT_IMAGES=' + project.getImageList().size())
