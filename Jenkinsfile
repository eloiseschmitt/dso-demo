pipeline {
  agent {
    kubernetes {
      yamlFile 'build-agent.yaml'
      defaultContainer 'maven'
      idleMinutes 1
    }
  }
  options { disableConcurrentBuilds() }
  stages {
    stage('Identify revision') {
      steps {
        container('jnlp') {
          script {
            env.SOURCE_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
            def subject = sh(script: 'git log -1 --format=%s', returnStdout: true).trim()
            env.PROMOTION_ONLY = (subject ==~ /ci: promote dev [0-9a-f]{40}/ &&
              sh(script: 'git diff --name-only HEAD^ HEAD', returnStdout: true).trim() == 'deploy/deployment.yaml').toString()
            if (env.PROMOTION_ONLY == 'true') {
              echo 'Manifest already published by the preceding build. No new image or commit.'
            }
          }
        }
      }
    }
    stage('Kubernetes Compliance') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      options { timeout(time: 5, unit: 'MINUTES') }
      steps {
        container('python') {
          sh '''
            set -eu
            rm -f k8s-compliance.xml
            work=$(mktemp -d)
            trap 'rm -rf "$work"' EXIT
            export HOME="$work"
            python -m venv "$work/venv"
            "$work/venv/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -r ci/requirements.txt
            "$work/venv/bin/python" -B -m pytest -p no:cacheprovider -q ci/test_kubernetes_compliance.py --junitxml=k8s-compliance.xml
          '''
        }
      }
      post {
        always {
          script {
            if (fileExists('k8s-compliance.xml')) {
              junit testResults: 'k8s-compliance.xml'
            }
          }
        }
      }
    }
    stage('Build') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      parallel {
        stage('Compile') {
          steps {
            container('maven') {
              sh 'mvn compile'
            }
          }
        }
      }
    }
    stage('Static Analysis') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      parallel {
        stage('Generate SBOM') {
          steps {
            container('maven') {
              sh '''
                mvn -B org.cyclonedx:cyclonedx-maven-plugin:2.9.1:makeAggregateBom
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'target/bom.xml,target/bom.json',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }
        stage('Unit Tests') {
          steps {
            container('maven') {
              sh 'mvn test'
            }
          }
        }
        stage('SCA') {
          steps {
            container('maven') {
              withCredentials([
                string(
                  credentialsId: 'nvd-api-key',
                  variable: 'NVD_API_KEY'
                )
              ]) {
                sh '''
                  mvn -B org.owasp:dependency-check-maven:12.2.2:check \
                    -DnvdApiKeyEnvironmentVariable=NVD_API_KEY
                '''
              }
            }
          }
          post {
            always {
              archiveArtifacts(
                artifacts: 'target/dependency-check-report.html',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }
//         stage('OSS License Checker') {
//           steps {
//             container('licensefinder') {
//               sh '''#!/bin/bash --login
//                 set -e
//
//                 rvm use default
//
//                 ruby --version
//                 gem --version
//                 license_finder --version
//                 mvn --version
//
//                 license_finder
//               '''
//             }
//           }
//         }
      }
    }
    stage('SAST') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      steps {
        container('maven') {
          sh '''
            set -eu
            test -d target/classes
            mvn -B spotbugs:spotbugs
            test -s target/spotbugsXml.xml
          '''
        }
      }
      post {
        success {
          archiveArtifacts(
            artifacts: 'target/spotbugsXml.xml',
            fingerprint: true,
            allowEmptyArchive: false
          )
        }
      }
    }
    stage('Package') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      parallel {
        stage('Create Jarfile') {
          steps {
            container('maven') {
              sh 'mvn package -DskipTests'
            }
          }
        }
      }
    }
    stage('Docker BnP') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      steps {
        container('kaniko') {
          sh '''
            set -eu

            mkdir -p reports

            /kaniko/executor \
              --dockerfile="$(pwd)/Dockerfile" \
              --context="$(pwd)" \
              --cache=true \
              --destination="docker.io/eloiseschmitt/dso-demo:${SOURCE_SHA}" \
              --tarPath="$(pwd)/image.tar" \
              --force

            ls -lh image.tar
          '''
        }
      }
    }
    stage('Image Analysis') {
      when { environment name: 'PROMOTION_ONLY', value: 'false' }
      parallel {

        stage('Image Linting') {
          steps {
            container('dockle') {
              sh '''
                set -eu

                dockle --version

                dockle \
                  --input image.tar \
                  --format json \
                  --exit-code 0 \
                  > reports/dockle-report.json
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'reports/dockle-report.json',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }

        stage('Image Scan') {
          steps {
            container('trivy') {
              sh '''
                set -eu

                trivy --version

                trivy image \
                  --input image.tar \
                  --scanners vuln \
                  --cache-dir /root/.cache/trivy \
                  --timeout 15m \
                  --format json \
                  --exit-code 0 \
                  --output reports/trivy-report.json
              '''
            }
          }
          post {
            success {
              archiveArtifacts(
                artifacts: 'reports/trivy-report.json',
                fingerprint: true,
                allowEmptyArchive: false
              )
            }
          }
        }
      }
    }
    stage('Deploy to Dev') {
      when {
        allOf {
          branch 'main'
          environment name: 'PROMOTION_ONLY', value: 'false'
        }
      }
      options { timeout(time: 12, unit: 'MINUTES') }
      steps {
        container('jnlp') {
          sh '''
            set -eu
            file=deploy/deployment.yaml
            git diff --exit-code HEAD -- "$file"
            test "$(git rev-parse HEAD)" = "$SOURCE_SHA"
            test "$(grep -c 'image: docker.io/eloiseschmitt/dso-demo:' "$file")" = 1
            sed -i "s|image: docker.io/eloiseschmitt/dso-demo:[0-9a-f]*$|image: docker.io/eloiseschmitt/dso-demo:$SOURCE_SHA|" "$file"
            grep -F "image: docker.io/eloiseschmitt/dso-demo:$SOURCE_SHA" "$file"
            git -c user.name=Jenkins -c user.email=jenkins@localhost commit -m "ci: promote dev $SOURCE_SHA" -- "$file"
          '''
          script {
            env.MANIFEST_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
          }
          withCredentials([gitUsernamePassword(credentialsId: 'github-dso-demo-write', gitToolName: 'Default')]) {
            sh 'git push https://github.com/eloiseschmitt/dso-demo.git HEAD:refs/heads/main'
          }
        }
        container('argocd') {
          withCredentials([string(credentialsId: 'argocd-jenkins-deployer-token', variable: 'ARGOCD_AUTH_TOKEN')]) {
            sh '''
              set +x
              set -eu
              export HOME="$(mktemp -d)"
              trap 'rm -rf "$HOME"' EXIT
              export ARGOCD_SERVER=argocd-server.argocd.svc:443
              cert=/etc/argo-cert/server.crt
              argocd app sync dso-demo --server-crt "$cert" --revision "$MANIFEST_SHA" --timeout 300
              argocd app wait dso-demo --server-crt "$cert" --sync --health --timeout 300
              argocd app get dso-demo --server-crt "$cert" -o yaml > "$HOME/status.yaml"
              grep -F "docker.io/eloiseschmitt/dso-demo:$SOURCE_SHA" "$HOME/status.yaml"
            '''
          }
        }
      }
    }
    stage('Dynamic Analysis') {
      when {
        allOf {
          branch 'main'
          environment name: 'PROMOTION_ONLY', value: 'false'
        }
      }
      parallel {
        stage('Smoke Test') {
          steps {
            container('maven') {
              retry(3) {
                sh '''
                  set -eu

                  java ci/SmokeTest.java \
                    http://dso-demo.dev.svc.cluster.local:8080/
                '''
              }
            }
          }
        }
      }
    }
  }
}
